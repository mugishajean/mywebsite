"""Shot components. Each returns frames for t in [0, length) at output size.

Map shots work on a *base* (an image scan in pixel coordinates, or a relief
map in lon/lat). The camera is a list of keyframes [x, y, width] in base
coordinates; overlays are positioned in base coordinates and drawn in screen
space every frame, so text stays crisp at any zoom.
"""
import math

import cv2
import numpy as np
from PIL import Image

from . import draw as D
from . import fx
from .config import PAL, PAPER, ROOT
from .geo import build_relief

Image.MAX_IMAGE_PIXELS = None


def L(v, lang):
    """Pick a language from {en:..., fr:...} or return plain values unchanged."""
    if isinstance(v, dict) and ("en" in v or "fr" in v):
        return v.get(lang) or v.get("en")
    return v


# =================================================================== bases
class Base:
    def __init__(self, img_u8):
        self.levels = [img_u8]
        while min(self.levels[-1].shape[:2]) > 600:
            p = self.levels[-1]
            self.levels.append(cv2.resize(p, (p.shape[1] // 2, p.shape[0] // 2), interpolation=cv2.INTER_AREA))
        self.h, self.w = img_u8.shape[:2]

    def to_px(self, pt):
        return float(pt[0]), float(pt[1])

    def w_to_px(self, w):
        return float(w)

    def view(self, cx, cy, cw, W, H):
        """Render the camera rect (centre cx,cy; width cw in base px) to W x H.

        Picks a pyramid level so the sampling ratio stays between 1 and 2,
        which avoids shimmer on fine engraving lines during slow moves.
        """
        ratio = cw / W  # base px per screen px
        lvl = 0
        while lvl + 1 < len(self.levels) and ratio / (2 ** (lvl + 1)) >= 1.0:
            lvl += 1
        img = self.levels[lvl]
        f = 2 ** lvl
        s = W / (cw / f)
        x0 = cx / f - (cw / f) / 2
        y0 = cy / f - (cw / f) * H / W / 2
        M = np.array([[s, 0, -x0 * s], [0, s, -y0 * s]], np.float32)
        return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


class ImageBase(Base):
    def __init__(self, path, tone=None):
        img = np.asarray(Image.open(ROOT / path).convert("RGB"))
        if tone == "sepia":
            # Engraving scans: warm the paper slightly so they sit in the grade.
            x = img.astype(np.float32) / 255
            lum = x @ np.array([0.299, 0.587, 0.114], np.float32)
            x = lum[..., None] * np.array([1.04, 0.98, 0.88], np.float32)
            img = np.clip(x * 255, 0, 255).astype(np.uint8)
        super().__init__(img)


class ReliefBase(Base):
    def __init__(self, bbox, ppd, **kw):
        img, self.proj = build_relief(tuple(bbox), ppd, **kw)
        super().__init__(img)

    def to_px(self, pt):
        x, y = self.proj(pt[0], pt[1])
        return float(x), float(y)

    def w_to_px(self, w):
        return float(self.proj.deg_to_px(w))


_BASES = {}


def get_base(name, spec):
    if name not in _BASES:
        if spec["type"] == "image":
            _BASES[name] = ImageBase(spec["file"], spec.get("tone"))
        elif spec["type"] == "relief":
            _BASES[name] = ReliefBase(spec["bbox"], spec["ppd"], **spec.get("opts", {}))
        else:
            raise ValueError(f"unknown base type {spec['type']}")
    return _BASES[name]


# ================================================================== camera
def camera_at(keys, base, u):
    """Interpolate camera keyframes at normalised time u (0..1).

    keys: [[x, y, w], ...] or [[x, y, w, u_k], ...]. Zoom interpolates in log
    space so the perceived zoom speed is constant.
    """
    ks = [list(k) for k in keys]
    n = len(ks)
    for i, k in enumerate(ks):
        if len(k) < 4:
            k.append(i / max(n - 1, 1))
    if n == 1:
        k = ks[0]
        return (*base.to_px(k[:2]), base.w_to_px(k[2]))
    for i in range(n - 1):
        a, b = ks[i], ks[i + 1]
        if u <= b[3] or i == n - 2:
            v = fx.ease_io((u - a[3]) / max(b[3] - a[3], 1e-6))
            ax, ay = base.to_px(a[:2])
            bx, by = base.to_px(b[:2])
            aw, bw = base.w_to_px(a[2]), base.w_to_px(b[2])
            w = math.exp(math.log(aw) * (1 - v) + math.log(bw) * v)
            return ax + (bx - ax) * v, ay + (by - ay) * v, w


# ============================================================== frame shell
class Shot:
    """Common shell: grade, vignette, date chip, caption, overlay timing."""

    def __init__(self, spec, ctx):
        self.s = spec
        self.ctx = ctx
        self.W, self.H = ctx["size"]
        self.k = ctx["scale"]  # UI scale relative to 1920 wide
        self.lang = ctx["lang"]
        self.tscale = spec.get("_tscale", 1.0)

    def T(self, t):
        """Authored overlay time -> actual time (stretches with the shot)."""
        return float(t) * self.tscale

    def content(self, t):  # -> uint8 RGB
        raise NotImplementedError

    def overlays(self, layer, t):
        pass

    def pre_grade(self, img, t):
        return img

    def frame(self, t, idx):
        img = self.content(t)
        img = self.pre_grade(img, t)
        g = self.s.get("grade", {})
        if g is False:
            x = img.astype(np.float32) / 255
        else:
            x = fx.grade(img, g if isinstance(g, dict) else None)
        x = self.spot(x, t)
        out = fx.finish(x, idx, vignette=self.s.get("vignette", True))
        layer = D.Layer(self.W, self.H)
        self.overlays(layer, t)
        self.chrome(layer, t)
        return fx.composite(out, layer.a if layer.used else None)

    def spot(self, x, t):
        sp = self.s.get("spot")
        if not sp:
            return x
        cx, cy = self.screen_pt(sp["at"], t) if hasattr(self, "screen_pt") else sp["at"]
        r = sp.get("r", 300) * self.k
        a = fx.ramp(t, self.T(sp.get("t", 0)), 0.8) * sp.get("dark", 0.55)
        yy, xx = np.ogrid[0:self.H, 0:self.W]
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        m = np.clip((d - r) / (r * 0.6), 0, 1)
        return x * (1 - a * m[..., None])

    def chrome(self, layer, t):
        k = self.k
        date = L(self.s.get("date"), self.lang)
        # Date chips are normally drawn at assembly (see render.assemble) so
        # they never ghost through dissolves; clips only draw them standalone.
        if date and self.ctx.get("chip_in_clip", False):
            spr, pad = D.chip_sprite(str(date), k)
            layer.blit(spr, 96 * k - pad, 70 * k - pad, fx.ramp(t, 0.15, 0.5))
        cap = L(self.s.get("caption"), self.lang)
        if cap:
            spr, pad = D.caption_sprite(cap, k)
            layer.blit(spr, 92 * k - pad, self.H - 74 * k - spr.shape[0] + pad, 0.92 * fx.ramp(t, 0.4, 0.8))


# ===================================================================== map
class MapShot(Shot):
    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.base = get_base(spec["base"], ctx["bases"][spec["base"]])
        self.dur = ctx["length"]
        self.move_dur = spec.get("_dur", self.dur)

    def cam(self, t):
        # Camera runs over the whole visible length, including the dissolve tail,
        # so motion never stops during a transition.
        return camera_at(self.s["cam"], self.base, t / max(self.dur, 1e-6))

    def content(self, t):
        cx, cy, cw = self.cam(t)
        self._cam = (cx, cy, cw)
        return self.base.view(cx, cy, cw, self.W, self.H)

    def screen_pt(self, pt, t):
        cx, cy, cw = self._cam
        s = self.W / cw
        x, y = self.base.to_px(pt)
        return (x - (cx - cw / 2)) * s, (y - (cy - cw * self.H / self.W / 2)) * s

    def overlays(self, layer, t):
        k = self.k
        for ov in self.s.get("overlays", []):
            t0 = self.T(ov.get("t", 0))
            if t < t0:
                continue
            fade_in = fx.ramp(t, t0, ov.get("fade", 0.6))
            op = fade_in
            if "t_out" in ov:
                op *= 1 - fx.ramp(t, self.T(ov["t_out"]), 0.5)
            if op <= 0.002:
                continue
            kind = ov["type"]
            tmp = D.Layer(self.W, self.H) if op < 0.999 else layer
            if kind == "tag":
                x, y = self.screen_pt(ov["at"], t)
                tmp.dot(x, y, 6 * k, PAL["tag_yellow"])
                spr, ax, ay = D.tag_sprite(L(ov["text"], self.lang), L(ov.get("sub"), self.lang), k)
                lift = 14 * k + (1 - fade_in) * 10 * k
                tmp.blit(spr, x - ax, y - ay - lift)
            elif kind == "plaque":
                x, y = self.screen_pt(ov["at"], t)
                dx, dy = [v * k for v in ov.get("offset", [120, -90])]
                grow = fx.ramp(t, t0, 0.5)
                tmp.ring(x, y, (14 * k) * (0.4 + 0.6 * grow), PAL["ring"], max(2, int(3 * k)))
                lf = fx.ramp(t, t0 + 0.25, 0.45)
                if lf > 0:
                    ang = math.atan2(dy, dx)
                    sx, sy = x + math.cos(ang) * 16 * k, y + math.sin(ang) * 16 * k
                    tmp.line((sx, sy), (sx + (x + dx - sx) * lf, sy + (y + dy - sy) * lf), PAL["ring"], max(2, int(2 * k)))
                spr, pad, pw, ph = D.plaque_sprite(L(ov["title"], self.lang), L(ov.get("sub"), self.lang), k)
                px = x + dx - (pw if dx < 0 else 0)
                py = y + dy - ph / 2
                tmp.blit(spr, px - pad, py - pad, fx.ramp(t, t0 + 0.55, 0.45))
            elif kind == "ring":
                x, y = self.screen_pt(ov["at"], t)
                tmp.ring(x, y, ov.get("r", 14) * k * (0.4 + 0.6 * fade_in), PAL["ring"], max(2, int(3 * k)))
            elif kind == "route":
                pts = [self.screen_pt(p, t) for p in ov["pts"]]
                pts = _catmull(pts, 8) if ov.get("smooth", True) else pts
                frac = fx.ramp(t, t0, self.T(ov.get("draw", 2.5)))
                tmp.route(pts, frac, thick=max(3, int(5 * k)), dash=26 * k, gap=16 * k)
                lab = ov.get("label")
                if lab and frac > 0.98:
                    lx, ly = self.screen_pt(ov.get("label_at", ov["pts"][len(ov["pts"]) // 2]), t)
                    spr, pad = D.caption_sprite(L(lab, self.lang), k)
                    tmp.blit(spr, lx - pad, ly - pad, fx.ramp(t, t0 + self.T(ov.get("draw", 2.5)), 0.5))
            elif kind == "label":
                # Plain italic map lettering (rivers, seas), centred on the point.
                x, y = self.screen_pt(ov["at"], t)
                spr, pad = D.caption_sprite(L(ov["text"], self.lang), k * ov.get("size", 1.0), ov.get("ink", "light"))
                tmp.blit(spr, x - spr.shape[1] / 2, y - spr.shape[0] / 2)
            elif kind == "glow":
                self._glow(tmp, ov, t)
            if tmp is not layer:
                layer.merge(tmp, op)

    def _glow(self, layer, ov, t):
        """Soft translucent area (no hard border): for regions whose extent is approximate."""
        sw, sh = self.W // 4, self.H // 4
        m = np.zeros((sh, sw), np.float32)
        cx, cy, cw = self._cam
        s = self.W / cw / 4
        for p in ov["pts"]:
            x, y = self.screen_pt(p[:2], t)
            r = self.base.w_to_px(p[2] if len(p) > 2 else ov.get("r", 1.0)) * s
            cv2.circle(m, (int(x / 4), int(y / 4)), max(1, int(r)), 1.0, -1, cv2.LINE_AA)
        blur = max(2.0, self.base.w_to_px(ov.get("feather", 0.4)) * s)
        m = cv2.GaussianBlur(m, (0, 0), blur)
        m = cv2.resize(m, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        col = np.array(ov.get("color", PAL["fill_kongo"]), np.float32)
        a = np.clip(m * ov.get("alpha", 0.4), 0, 1)
        add = np.concatenate([col[None, None] * a[..., None], (a * 255)[..., None]], 2)
        tmpL = D.Layer(self.W, self.H)
        tmpL.a = np.clip(add + 0.5, 0, 255).astype(np.uint8)
        tmpL.used = True
        # Keep fills underneath existing labels.
        tmpL.merge(layer, 1.0)
        layer.a, layer.used = tmpL.a, True


def _catmull(pts, n):
    pts = np.asarray(pts, np.float64)
    if len(pts) < 3:
        return pts
    P = np.vstack([pts[0], pts, pts[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for u in np.linspace(0, 1, n, endpoint=False):
            u2, u3 = u * u, u * u * u
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3))
    out.append(P[-2])
    return np.array(out)


# =================================================================== cards
_TEX = {}


def card_texture(W, H, color=PAL["card_bg"]):
    """Textured blue-grey background from the 1591 paper scan."""
    key = (W, H, tuple(color))
    if key not in _TEX:
        p = np.asarray(Image.open(PAPER).convert("L"), np.float32)[60:-60, 140:-60]
        p = cv2.resize(p, (W, H), interpolation=cv2.INTER_CUBIC)
        p = p / np.median(p)
        hi = p - cv2.GaussianBlur(p, (0, 0), 30)
        tex = np.array(color, np.float32)[None, None] * (1 + 1.8 * hi[..., None]) * (0.92 + 0.08 * p[..., None])
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
        tex *= (1.08 - 0.5 * d ** 2)[..., None]
        _TEX[key] = np.clip(tex, 0, 255).astype(np.uint8)
    return _TEX[key]


class _BlurBg:
    """Blurred, darkened map background for cards, with slow drift."""

    def __init__(self, shot, spec):
        self.shot = shot
        self.bg = None
        if spec.get("bg_base"):
            b = get_base(spec["bg_base"], shot.ctx["bases"][spec["bg_base"]])
            lvl = b.levels[min(2, len(b.levels) - 1)]
            img = cv2.GaussianBlur(lvl, (0, 0), 6)
            self.bg = Base((img.astype(np.float32) * spec.get("bg_dim", 0.55)).astype(np.uint8))
            self.cam = spec.get("bg_cam")

    def frame(self, t):
        W, H = self.shot.W, self.shot.H
        if self.bg is None:
            return card_texture(W, H).copy()
        u = t / max(self.shot.ctx["length"], 1e-6)
        if self.cam:
            # bg_cam is given as fractions of the base: [fx, fy, fw]
            ks = [[k[0] * self.bg.w, k[1] * self.bg.h, k[2] * self.bg.w] for k in self.cam]
            cx, cy, cw = camera_at(ks, self.bg, u)
        else:
            cx, cy, cw = self.bg.w / 2, self.bg.h / 2, self.bg.w * (0.8 - 0.05 * u)
        return self.bg.view(cx, cy, cw, W, H)


def _wipe(spr, p, soft=0.12):
    """Reveal a premultiplied sprite left-to-right with a soft edge."""
    if p >= 1:
        return spr
    w = spr.shape[1]
    xs = np.linspace(0, 1, w, dtype=np.float32)
    m = np.clip((p * (1 + soft) - xs) / soft, 0, 1)
    return (spr.astype(np.float32) * m[None, :, None]).astype(np.uint8)


class TitleCard(Shot):
    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        k = self.k
        lines = []
        for i, ln in enumerate(spec["lines"]):
            style = ln.get("style", "title" if i == 0 else "sub")
            text = L(ln["text"], self.lang)
            if style == "title":
                lines.append((text, "display", 66 * k, PAL["cream"], int(18 * k)))
            elif style == "kicker":
                lines.append((text, "smallcaps", 34 * k, PAL["gold"], int(14 * k)))
            else:
                lines.append((text, "serif_italic", 38 * k, PAL["plaque_sub"], int(10 * k)))
        self.items = []
        for i, ln in enumerate(lines):
            img = D.text_block([ln], w_max=int(1500 * k))
            spr, pad = D.sprite_from_pil(img, radius=int(10 * k), alpha=150)
            self.items.append((spr, pad, spec["lines"][i].get("t", 0.4 + 0.9 * i)))

    def content(self, t):
        return self.bg.frame(t)

    def overlays(self, layer, t):
        k = self.k
        total_h = sum(s.shape[0] - 2 * p for s, p, _ in self.items)
        y = self.H / 2 - total_h / 2 + self.s.get("y_offset", 0) * k
        for spr, pad, t0 in self.items:
            t0 = self.T(t0)
            p = fx.ramp(t, t0, 1.1)
            x = self.W / 2 - (spr.shape[1] - 2 * pad) / 2
            if p > 0:
                layer.blit(_wipe(spr, p), x - pad, y - pad)
            y += spr.shape[0] - 2 * pad


class PortraitCard(Shot):
    """Framed portrait over a blurred map, brush title + small-caps subtitle."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        img = Image.open(ROOT / spec["image"]).convert("RGB")
        if spec.get("crop"):
            img = img.crop(tuple(spec["crop"]))
        k = self.k
        target_h = int(spec.get("height", 760) * k)
        sc = target_h / img.height
        img = img.resize((int(img.width * sc * 1.06), int(target_h * 1.06)), Image.LANCZOS)
        self.pimg = np.asarray(img)
        self.ph = target_h
        self.pw = int(img.width / 1.06)
        title = L(spec["title"], self.lang)
        sub = L(spec.get("sub"), self.lang)
        lines = [(title, "brush", 76 * k, PAL["cream"], int(10 * k))]
        if sub:
            lines.append((sub, "smallcaps_semi", 32 * k, PAL["gold"], 0))
        self.text_spr, self.text_pad = D.sprite_from_pil(D.text_block(lines, w_max=int(760 * k)), radius=int(9 * k), alpha=190)

    def content(self, t):
        frame = self.bg.frame(t)
        k = self.k
        u = t / max(self.ctx["length"], 1e-6)
        z = 1.0 + 0.05 * fx.ease_io(u)  # slow push inside the frame
        ih, iw = self.pimg.shape[:2]
        cw, ch = int(self.pw / z * 1.0), int(self.ph / z * 1.0)
        cx, cy = iw // 2, ih // 2 - int(0.04 * ih * u)
        crop = self.pimg[max(0, cy - ch // 2):cy - ch // 2 + ch, max(0, cx - cw // 2):cx - cw // 2 + cw]
        crop = cv2.resize(crop, (self.pw, self.ph), interpolation=cv2.INTER_CUBIC)
        side = self.s.get("side", "right")
        x0 = int(self.W - 230 * k - self.pw) if side == "right" else int(230 * k)
        y0 = int((self.H - self.ph) / 2)
        # drop shadow + gold frame
        sh = np.zeros((self.H, self.W), np.float32)
        cv2.rectangle(sh, (x0 + int(10 * k), y0 + int(14 * k)), (x0 + self.pw + int(10 * k), y0 + self.ph + int(14 * k)), 1.0, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), 18 * k)
        frame = (frame.astype(np.float32) * (1 - 0.6 * sh[..., None])).astype(np.uint8)
        b = int(6 * k)
        cv2.rectangle(frame, (x0 - b, y0 - b), (x0 + self.pw + b - 1, y0 + self.ph + b - 1), PAL["gold"], -1)
        cv2.rectangle(frame, (x0 - b + 3, y0 - b + 3), (x0 + self.pw + b - 4, y0 + self.ph + b - 4), (60, 46, 30), 1)
        frame[y0:y0 + self.ph, x0:x0 + self.pw] = crop
        return frame

    def overlays(self, layer, t):
        k = self.k
        side = self.s.get("side", "right")
        p = fx.ramp(t, self.T(self.s.get("text_t", 0.5)), 1.0)
        tw = self.text_spr.shape[1] - 2 * self.text_pad
        th = self.text_spr.shape[0] - 2 * self.text_pad
        x = 200 * k if side == "right" else self.W - 200 * k - tw
        y = self.H / 2 - th / 2
        if p > 0:
            layer.blit(_wipe(self.text_spr, p), x - self.text_pad, y - self.text_pad)


class QuoteCard(Shot):
    """Quoted or paraphrased text over a dark blurred background, gold rule at left."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        k = self.k
        q = L(spec["text"], self.lang)
        lines = [(q, "serif_italic", 50 * k, PAL["cream"], int(26 * k))]
        if spec.get("by"):
            lines.append((L(spec["by"], self.lang), "smallcaps", 32 * k, PAL["gold"], int(8 * k)))
        if spec.get("note"):
            lines.append((L(spec["note"], self.lang), "serif_italic", 25 * k, PAL["plaque_sub"], 0))
        self.spr, self.pad = D.sprite_from_pil(D.text_block(lines, w_max=int(1250 * k)), radius=int(9 * k), alpha=200)

    def content(self, t):
        return self.bg.frame(t)

    def overlays(self, layer, t):
        k = self.k
        th = self.spr.shape[0] - 2 * self.pad
        x, y = 330 * k, self.H / 2 - th / 2
        bar = fx.ramp(t, self.T(0.2), 0.7)
        if bar > 0:
            layer.line((x - 40 * k, y + th / 2 - th / 2 * bar), (x - 40 * k, y + th / 2 + th / 2 * bar), PAL["gold"], max(3, int(4 * k)))
        p = fx.ramp(t, self.T(self.s.get("text_t", 0.5)), self.T(self.s.get("reveal", 1.6)))
        if p > 0:
            layer.blit(_wipe(self.spr, p, soft=0.08), x - self.pad, y - self.pad)


class FlowCard(Shot):
    """Boxes connected by arrows, revealed step by step (1920-wide layout coords)."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        k = self.k
        self.nodes = []
        for n in spec["nodes"]:
            title = L(n["text"], self.lang)
            sub = L(n.get("sub"), self.lang)
            spr, pad, w, h = D.plaque_sprite(title, sub, k, tuple(n["color"]) if n.get("color") else None)
            self.nodes.append(dict(spr=spr, pad=pad, w=w, h=h, x=n["x"] * k, y=n["y"] * k, t=n.get("t", 0)))
        self.head = None
        if spec.get("heading"):
            img = D.text_block([(L(spec["heading"], self.lang), "brush", 64 * k, PAL["cream"], 0)])
            self.head = D.sprite_from_pil(img, radius=int(8 * k))

    def content(self, t):
        return self.bg.frame(t)

    def _edge_pts(self, a, b):
        ax, ay, bx, by = a["x"], a["y"], b["x"], b["y"]
        d = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / d, (by - ay) / d

        def exit_dist(n, ux, uy):
            hw, hh = n["w"] / 2 + 14 * self.k, n["h"] / 2 + 14 * self.k
            return min(hw / abs(ux) if ux else 1e9, hh / abs(uy) if uy else 1e9)

        return (ax + ux * exit_dist(a, ux, uy), ay + uy * exit_dist(a, ux, uy)), (bx - ux * exit_dist(b, ux, uy), by - uy * exit_dist(b, ux, uy))

    def overlays(self, layer, t):
        k = self.k
        if self.head:
            spr, pad = self.head
            layer.blit(_wipe(spr, fx.ramp(t, self.T(0.2), 0.9)), self.W / 2 - (spr.shape[1] - 2 * pad) / 2 - pad, 120 * k - pad)
        for e in self.s.get("edges", []):
            a, b = self.nodes[e[0]], self.nodes[e[1]]
            t0 = self.T(e[2] if len(e) > 2 else max(a["t"], b["t"]) - 0.6)
            frac = fx.ramp(t, t0, 0.7)
            if frac > 0:
                p0, p1 = self._edge_pts(a, b)
                layer.route([p0, p1], frac, dash=1e6, gap=0, thick=max(3, int(4 * k)))
        for n in self.nodes:
            op = fx.ramp(t, self.T(n["t"]), 0.6)
            if op > 0:
                layer.blit(n["spr"], n["x"] - n["w"] / 2 - n["pad"], n["y"] - n["h"] / 2 - n["pad"] + (1 - op) * 12 * k, op)


class SlotCard(Shot):
    """Placeholder for AI art that does not exist yet. Deliberately obvious."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        k = self.k
        lines = [("AI ART SLOT · " + spec["slot"], "smallcaps", 40 * k, PAL["gold"], int(14 * k)),
                 (L(spec["brief"], self.lang), "serif_italic", 32 * k, PAL["cream"], 0)]
        self.spr, self.pad = D.sprite_from_pil(D.text_block(lines, w_max=int(1300 * k)), shadow=False)

    def content(self, t):
        tex = card_texture(self.W, self.H, (44, 48, 54)).copy()
        k = self.k
        m = int(160 * k)
        ph = (t * 40) % 40
        for x in np.arange(m - 40 + ph, self.W - m, 40):
            if x > m:
                cv2.line(tex, (int(x), m), (int(min(x + 20, self.W - m)), m), (120, 110, 90), 2, cv2.LINE_AA)
                cv2.line(tex, (int(x), self.H - m), (int(min(x + 20, self.W - m)), self.H - m), (120, 110, 90), 2, cv2.LINE_AA)
        cv2.line(tex, (m, m), (m, self.H - m), (120, 110, 90), 2, cv2.LINE_AA)
        cv2.line(tex, (self.W - m, m), (self.W - m, self.H - m), (120, 110, 90), 2, cv2.LINE_AA)
        return tex

    def overlays(self, layer, t):
        layer.blit(self.spr, self.W / 2 - self.spr.shape[1] / 2, self.H / 2 - self.spr.shape[0] / 2)


class BlackCard(Shot):
    def content(self, t):
        return np.zeros((self.H, self.W, 3), np.uint8)


COMPONENTS = {
    "map": MapShot,
    "title": TitleCard,
    "portrait": PortraitCard,
    "quote": QuoteCard,
    "flow": FlowCard,
    "slot": SlotCard,
    "black": BlackCard,
}
