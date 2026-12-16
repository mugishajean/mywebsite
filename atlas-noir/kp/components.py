"""Shot components. Each returns frames for t in [0, length) at output size.

Map/image shots work on a *base* (an image in pixel coordinates, a relief map
in lon/lat, or with `image:` an image in normalised 0..1 coordinates). The
camera is a list of keyframes [x, y, width] in base coordinates.

Overlays come in two families, and any shot type can use either:
  * anchored  (tag, plaque, ring, route, label, glow): positioned with `at`
    in the shot's coordinate system (base coords on maps, 1920x1080 screen
    coords on cards), drawn crisply in screen space every frame;
  * screen    (figure, brush, stack, particles): positioned with `pos` in
    1920x1080 screen coordinates, independent of the camera.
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


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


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
        ratio = cw / W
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
def camera_at(keys, base, u, conv=None):
    """Interpolate camera keyframes at normalised time u (0..1).

    keys: [[x, y, w], ...] or [[x, y, w, u_k], ...]. Zoom interpolates in log
    space so the perceived zoom speed is constant. `conv` maps a key's
    (x, y, w) to base pixels when keys are not already in base units.
    """
    ks = [list(k) for k in keys]
    n = len(ks)
    for i, k in enumerate(ks):
        if len(k) < 4:
            k.append(i / max(n - 1, 1))

    def px(k):
        if conv:
            return conv(k)
        x, y = base.to_px(k[:2])
        return x, y, base.w_to_px(k[2])

    if n == 1:
        return px(ks[0])
    for i in range(n - 1):
        a, b = ks[i], ks[i + 1]
        if u <= b[3] or i == n - 2:
            v = fx.ease_io((u - a[3]) / max(b[3] - a[3], 1e-6))
            ax, ay, aw = px(a)
            bx, by, bw = px(b)
            w = math.exp(math.log(aw) * (1 - v) + math.log(bw) * v)
            return ax + (bx - ax) * v, ay + (by - ay) * v, w


# ============================================================== frame shell
class Shot:
    """Common shell: grade, overlays, captions, shake."""

    def __init__(self, spec, ctx):
        self.s = spec
        self.ctx = ctx
        self.W, self.H = ctx["size"]
        self.k = ctx["scale"]
        self.lang = ctx["lang"]
        self.tscale = spec.get("_tscale", 1.0)
        self.length = ctx["length"]

    def T(self, t):
        """Authored overlay time -> actual time (stretches with the shot)."""
        return float(t) * self.tscale

    # ---- hooks
    def content(self, t):
        raise NotImplementedError

    def pre_grade(self, img, t):
        return img

    def post(self, x, t):
        """Float-frame hook after grade, before vignette (used for flashes)."""
        return x

    def screen_pt(self, pt, t):
        return pt[0] * self.k, pt[1] * self.k

    # ---- frame
    def frame(self, t, idx):
        img = self.pre_grade(self.content(t), t)
        g = self.s.get("grade", {})
        if g is False:
            x = img.astype(np.float32) / 255
        else:
            x = fx.grade(img, g if isinstance(g, dict) else None)
        x = self.spot(x, t)
        dim = self.s.get("dim")
        if dim:
            x = x * (1 - dim)
        x = self.post(x, t)
        out = fx.finish(x, idx, vignette=self.s.get("vignette", True))
        layer = D.Layer(self.W, self.H)
        self.overlays(layer, t)
        self.chrome(layer, t)
        out = fx.composite(out, layer.a if layer.used else None)
        return self.shake(out, t)

    def spot(self, x, t):
        sp = self.s.get("spot")
        if not sp:
            return x
        cx, cy = self.screen_pt(sp["at"], t)
        r = sp.get("r", 300) * self.k
        a = fx.ramp(t, self.T(sp.get("t", 0)), 0.8) * sp.get("dark", 0.55)
        yy, xx = np.ogrid[0:self.H, 0:self.W]
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        m = np.clip((d - r) / (r * 0.6), 0, 1)
        return x * (1 - a * m[..., None])

    def shake(self, frame, t):
        for sh in self.s.get("shake", []):
            t0, dur = self.T(sh.get("t", 0)), sh.get("dur", 0.35)
            if t0 <= t < t0 + dur:
                u = (t - t0) / dur
                amp = sh.get("amp", 14) * self.k * (1 - u) ** 2
                dx = amp * math.sin(t * 97.0)
                dy = amp * math.cos(t * 83.0) * 0.7
                M = np.float32([[1.02, 0, dx - self.W * 0.01], [0, 1.02, dy - self.H * 0.01]])
                frame = cv2.warpAffine(frame, M, (self.W, self.H), borderMode=cv2.BORDER_REFLECT)
        return frame

    def chrome(self, layer, t):
        k = self.k
        date = L(self.s.get("date"), self.lang)
        if date and self.ctx.get("chip_in_clip", False):
            spr, pad = D.chip_sprite(str(date), k)
            layer.blit(spr, 96 * k - pad, 70 * k - pad, fx.ramp(t, 0.15, 0.5))
        cap = L(self.s.get("caption"), self.lang)
        if cap and self.ctx.get("theme") == "modern":
            from .modern import caption_sprite as mcap
            spr = mcap(cap, k, False)
            layer.blit(spr, 64 * k, self.H - 58 * k, 0.95 * fx.ramp(t, 0.3, 0.5))
            cap = None
        if cap:
            spr, pad = D.caption_sprite(cap, k)
            layer.blit(spr, 92 * k - pad, self.H - 74 * k - spr.shape[0] + pad, 0.92 * fx.ramp(t, 0.4, 0.8))

    # ---- overlays
    def overlays(self, layer, t):
        for ov in self.s.get("overlays", []):
            t0 = self.T(ov.get("t", 0))
            if t < t0:
                continue
            fade_in = fx.ramp(t, t0, ov.get("fade", 0.6))
            op = fade_in
            if "t_out" in ov:
                op *= 1 - fx.ramp(t, self.T(ov["t_out"]), ov.get("fade_out", 0.5))
            if op <= 0.002:
                continue
            tmp = D.Layer(self.W, self.H) if (op < 0.999 and ov["type"] not in ("figure", "brush", "particles", "verdict", "stat", "lower3", "loc", "chapters")) else layer
            self.draw_overlay(ov, tmp, t, t0, fade_in, op)
            if tmp is not layer:
                layer.merge(tmp, op)

    def draw_overlay(self, ov, layer, t, t0, fade_in, op):
        k = self.k
        kind = ov["type"]
        if kind == "tag":
            x, y = self.screen_pt(ov["at"], t)
            layer.dot(x, y, 6 * k, PAL["tag_yellow"])
            spr, ax, ay = D.tag_sprite(L(ov["text"], self.lang), L(ov.get("sub"), self.lang), k)
            lift = 14 * k + (1 - fade_in) * 10 * k
            layer.blit(spr, x - ax, y - ay - lift)
        elif kind == "plaque":
            x, y = self.screen_pt(ov["at"], t)
            dx, dy = [v * k for v in ov.get("offset", [120, -90])]
            grow = fx.ramp(t, t0, 0.5)
            layer.ring(x, y, (14 * k) * (0.4 + 0.6 * grow), PAL["ring"], max(2, int(3 * k)))
            lf = fx.ramp(t, t0 + 0.25, 0.45)
            if lf > 0:
                ang = math.atan2(dy, dx)
                sx, sy = x + math.cos(ang) * 16 * k, y + math.sin(ang) * 16 * k
                layer.line((sx, sy), (sx + (x + dx - sx) * lf, sy + (y + dy - sy) * lf), PAL["ring"], max(2, int(2 * k)))
            spr, pad, pw, ph = D.plaque_sprite(L(ov["title"], self.lang), L(ov.get("sub"), self.lang), k)
            px = x + dx - (pw if dx < 0 else 0)
            py = y + dy - ph / 2
            layer.blit(spr, px - pad, py - pad, fx.ramp(t, t0 + 0.55, 0.45))
        elif kind == "ring":
            x, y = self.screen_pt(ov["at"], t)
            layer.ring(x, y, ov.get("r", 14) * k * (0.4 + 0.6 * fade_in), PAL["ring"], max(2, int(3 * k)))
        elif kind == "route":
            pts = [self.screen_pt(p, t) for p in ov["pts"]]
            pts = _catmull(pts, 8) if ov.get("smooth", True) else pts
            frac = fx.ramp(t, t0, self.T(ov.get("draw", 2.5)))
            layer.route(pts, frac, thick=max(3, int(5 * k)), dash=26 * k, gap=16 * k)
            lab = ov.get("label")
            if lab and frac > 0.98:
                lx, ly = self.screen_pt(ov.get("label_at", ov["pts"][len(ov["pts"]) // 2]), t)
                spr, pad = D.caption_sprite(L(lab, self.lang), k)
                layer.blit(spr, lx - pad, ly - pad, fx.ramp(t, t0 + self.T(ov.get("draw", 2.5)), 0.5))
        elif kind == "label":
            x, y = self.screen_pt(ov["at"], t)
            spr, pad = D.caption_sprite(L(ov["text"], self.lang), k * ov.get("size", 1.0), ov.get("ink", "light"))
            layer.blit(spr, x - spr.shape[1] / 2, y - spr.shape[0] / 2)
        elif kind == "glow":
            self._glow(layer, ov, t)
        elif kind == "figure":
            self._figure(layer, ov, t, t0, op)
        elif kind == "brush":
            self._brush(layer, ov, t, t0, op)
        elif kind == "stack":
            self._stack(layer, ov, t, t0)
        elif kind == "particles":
            self._particles(layer, ov, t)
        elif kind == "verdict":
            from . import brand as B
            v = B.VERDICT[ov["status"]]
            label = L(ov.get("text"), self.lang) or v[self.lang]
            spr, pad = B.verdict_sprite(label, v["color"], self.k * ov.get("scale", 1.35), ov.get("angle", -4.0))
            u = (t - t0) / 0.25
            if u < 1:  # stamp: drop in from slightly larger
                s = 1 + 0.4 * (1 - ease_out(u))
                hh, ww = spr.shape[:2]
                spr = cv2.resize(spr, (max(1, int(ww * s)), max(1, int(hh * s))), interpolation=cv2.INTER_LINEAR)
                op = op * fx.smooth(u * 1.5)
            x, y = ov["pos"][0] * self.k, ov["pos"][1] * self.k
            layer.blit(spr, x - spr.shape[1] / 2, y - spr.shape[0] / 2, op)
        else:
            from .modern import draw_modern_overlay
            if not draw_modern_overlay(self, ov, layer, t, t0, op):
                raise ValueError(f"unknown overlay type {kind}")

    # ---- screen overlays
    def _figure(self, layer, ov, t, t0, op):
        k = self.k
        spr, pad, w, h = D.figure_sprite(ov["file"], int(ov.get("h", 820) * k), bool(ov.get("flip", False)),
                                         float(ov.get("fade_bottom", 0.18)), int(round(k * 100)))
        x, y = ov["pos"][0] * k, ov["pos"][1] * k  # bottom-centre anchor
        enter = ov.get("enter", "left")
        e = ease_out((t - t0) / ov.get("enter_dur", 0.9))
        dist = ov.get("enter_dist", 260) * k
        if enter == "left":
            x -= dist * (1 - e)
        elif enter == "right":
            x += dist * (1 - e)
        elif enter == "up":
            y += dist * 0.5 * (1 - e)
        x += ov.get("drift", 0) * k * (t - t0)
        o = op * (fx.smooth((t - t0) / 0.5) if enter != "none" else 1.0)
        layer.blit(spr, x - w / 2 - pad, y - h - pad, o)

    def _brush(self, layer, ov, t, t0, op):
        k = self.k
        style = ov.get("style", "red")
        spr, pad = D.brush_sprite(L(ov["text"], self.lang), int(ov.get("size", 150) * k), style)
        x, y = ov["pos"][0] * k, ov["pos"][1] * k
        anim = ov.get("anim", "stamp")
        if anim == "stamp":
            u = (t - t0) / 0.28
            if u < 1:
                s = 1 + 0.35 * (1 - ease_out(u))
                hh, ww = spr.shape[:2]
                spr = cv2.resize(spr, (max(1, int(ww * s)), max(1, int(hh * s))), interpolation=cv2.INTER_LINEAR)
                op = op * fx.smooth(u * 1.6)
        elif anim == "wipe":
            spr = _wipe(spr, fx.ramp(t, t0, ov.get("reveal", 0.8)))
        align = ov.get("align", "center")
        hh, ww = spr.shape[:2]
        bx = x - ww / 2 if align == "center" else (x - pad if align == "left" else x - ww + pad)
        layer.blit(spr, bx, y - hh / 2, op)

    def _stack(self, layer, ov, t, t0):
        k = self.k
        x, y = ov["pos"][0] * k, ov["pos"][1] * k
        dt = ov.get("dt", 0.6)
        for i, it in enumerate(ov["items"]):
            ti = t0 + self.T(dt * i)
            if t < ti:
                break
            o = fx.ramp(t, ti, 0.35)
            spr, pad, pw, ph = D.plaque_sprite(L(it["title"], self.lang), L(it.get("sub"), self.lang),
                                               k * ov.get("scale", 1.0))
            layer.blit(spr, x - pad + (1 - o) * -30 * k, y - pad, o)
            y += ph + ov.get("gap", 14) * k

    def _particles(self, layer, ov, t):
        """Drifting dust / embers. Deterministic per shot (seeded)."""
        k = self.k
        n = ov.get("count", 70)
        rng = np.random.default_rng(ov.get("seed", 5))
        x0 = rng.random(n) * self.W
        y0 = rng.random(n) * self.H
        r = (rng.random(n) * (ov.get("rmax", 3.2) - 1.0) + 1.0) * k
        sp = (rng.random(n) * 0.7 + 0.3) * ov.get("speed", 28) * k
        ph = rng.random(n) * 6.28
        col = ov.get("color", [255, 196, 120])
        a = ov.get("alpha", 0.75)
        for i in range(n):
            yy = (y0[i] - sp[i] * t) % (self.H + 40) - 20
            xx = x0[i] + 18 * k * math.sin(t * 0.9 + ph[i])
            tw = 0.55 + 0.45 * math.sin(t * 2.3 + ph[i] * 3)
            al = int(255 * a * tw)
            c = (int(xx * 16), int(yy * 16))
            cv2.circle(layer.a, c, int(r[i] * 2.6 * 16), (col[0] * al // 765, col[1] * al // 765, col[2] * al // 765, al // 3), -1, cv2.LINE_AA, 4)
            cv2.circle(layer.a, c, int(r[i] * 16), (col[0] * al // 255, col[1] * al // 255, col[2] * al // 255, al), -1, cv2.LINE_AA, 4)
        layer.used = True

    def _glow(self, layer, ov, t):
        """Soft translucent area (no hard border): for regions whose extent is approximate."""
        base = getattr(self, "base", None)
        if base is None:
            return
        sw, sh = self.W // 4, self.H // 4
        m = np.zeros((sh, sw), np.float32)
        cx, cy, cw = self._cam
        s = self.W / cw / 4
        for p in ov["pts"]:
            x, y = self.screen_pt(p[:2], t)
            r = base.w_to_px(p[2] if len(p) > 2 else ov.get("r", 1.0)) * s
            cv2.circle(m, (int(x / 4), int(y / 4)), max(1, int(r)), 1.0, -1, cv2.LINE_AA)
        blur = max(2.0, base.w_to_px(ov.get("feather", 0.4)) * s)
        m = cv2.GaussianBlur(m, (0, 0), blur)
        m = cv2.resize(m, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        col = np.array(ov.get("color", PAL["fill_kongo"]), np.float32)
        a = np.clip(m * ov.get("alpha", 0.4), 0, 1)
        add = np.concatenate([col[None, None] * a[..., None], (a * 255)[..., None]], 2)
        tmpL = D.Layer(self.W, self.H)
        tmpL.a = np.clip(add + 0.5, 0, 255).astype(np.uint8)
        tmpL.used = True
        tmpL.merge(layer, 1.0)
        layer.a, layer.used = tmpL.a, True


# ===================================================================== map
class MapShot(Shot):
    """Camera over a base. `base:` names a declared base; `image:` uses an image
    directly, with camera keys and anchored overlays in normalised 0..1 units."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        if spec.get("image"):
            self.base = get_base("img:" + spec["image"] + ":" + str(spec.get("tone")),
                                 {"type": "image", "file": spec["image"], "tone": spec.get("tone")})
            self.norm = True
        else:
            self.base = get_base(spec["base"], ctx["bases"][spec["base"]])
            self.norm = False
        self.dur = ctx["length"]

    def _conv(self, k):
        if self.norm:
            return k[0] * self.base.w, k[1] * self.base.h, k[2] * self.base.w
        x, y = self.base.to_px(k[:2])
        return x, y, self.base.w_to_px(k[2])

    def cam(self, t):
        keys = self.s.get("cam", [[0.5, 0.5, 1.0], [0.5, 0.5, 0.86]] if self.norm else None)
        cx, cy, cw = camera_at(keys, self.base, t / max(self.dur, 1e-6), self._conv)
        # Never show beyond the image edge on normalised image shots.
        if self.norm:
            cw = min(cw, self.base.w, self.base.h * self.W / self.H)
            hh = cw * self.H / self.W
            cx = min(max(cx, cw / 2), self.base.w - cw / 2)
            cy = min(max(cy, hh / 2), self.base.h - hh / 2)
        return cx, cy, cw

    def content(self, t):
        cx, cy, cw = self.cam(t)
        self._cam = (cx, cy, cw)
        return self.base.view(cx, cy, cw, self.W, self.H)

    def screen_pt(self, pt, t):
        cx, cy, cw = self._cam
        s = self.W / cw
        if self.norm:
            x, y = pt[0] * self.base.w, pt[1] * self.base.h
        else:
            x, y = self.base.to_px(pt)
        return (x - (cx - cw / 2)) * s, (y - (cy - cw * self.H / self.W / 2)) * s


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
    """Card background: blurred base, sharp image (`bg_image`), or texture."""

    def __init__(self, shot, spec):
        self.shot = shot
        self.bg = None
        self.cam = spec.get("bg_cam")
        if spec.get("bg_image"):
            img = np.asarray(Image.open(ROOT / spec["bg_image"]).convert("RGB"))
            if spec.get("bg_blur"):
                img = cv2.GaussianBlur(img, (0, 0), spec["bg_blur"])
            self.bg = Base((img.astype(np.float32) * spec.get("bg_dim", 1.0)).astype(np.uint8))
        elif spec.get("bg_base"):
            b = get_base(spec["bg_base"], shot.ctx["bases"][spec["bg_base"]])
            lvl = b.levels[min(2, len(b.levels) - 1)]
            img = cv2.GaussianBlur(lvl, (0, 0), 6)
            self.bg = Base((img.astype(np.float32) * spec.get("bg_dim", 0.55)).astype(np.uint8))

    def frame(self, t):
        W, H = self.shot.W, self.shot.H
        if self.bg is None:
            return card_texture(W, H).copy()
        u = t / max(self.shot.length, 1e-6)
        if self.cam:
            ks = [[k[0] * self.bg.w, k[1] * self.bg.h, k[2] * self.bg.w] for k in self.cam]
            cx, cy, cw = camera_at(ks, self.bg, u)
        else:
            cw = min(self.bg.w, self.bg.h * W / H) * (0.98 - 0.08 * fx.ease_io(u))
            cx, cy = self.bg.w / 2, self.bg.h / 2
        return self.bg.view(cx, cy, cw, W, H)


def _wipe(spr, p, soft=0.12):
    """Reveal a premultiplied sprite left-to-right with a soft edge."""
    if p >= 1:
        return spr
    w = spr.shape[1]
    xs = np.linspace(0, 1, w, dtype=np.float32)
    m = np.clip((p * (1 + soft) - xs) / soft, 0, 1)
    return (spr.astype(np.float32) * m[None, :, None]).astype(np.uint8)


def _glint(spr, p, width=0.12, color=(255, 236, 190)):
    """Additive light sweep across a sprite's opaque pixels; p 0..1."""
    h, w = spr.shape[:2]
    xs = np.linspace(-0.3, 1.3, w, dtype=np.float32)[None, :]
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    band = np.exp(-(((xs + ys * 0.25) - (p * 1.6 - 0.3)) / width) ** 2)
    a = spr[..., 3].astype(np.float32) / 255 * band
    g = np.zeros_like(spr, dtype=np.float32)
    g[..., 0], g[..., 1], g[..., 2] = a * color[0], a * color[1], a * color[2]
    g[..., 3] = 0  # additive: no alpha coverage
    return g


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
                lines.append((text, "display", ln.get("size", 66) * k, PAL["cream"], int(18 * k)))
            elif style == "kicker":
                lines.append((text, "smallcaps", 34 * k, PAL["gold"], int(14 * k)))
            else:
                lines.append((text, "serif_italic", 38 * k, PAL["plaque_sub"], int(10 * k)))
        self.items = []
        for i, ln in enumerate(lines):
            img = D.text_block([ln], w_max=int(spec.get("w_max", 1500) * k), align=spec.get("align", "center"))
            spr, pad = D.sprite_from_pil(img, radius=int(10 * k), alpha=170)
            self.items.append((spr, pad, spec["lines"][i].get("t", 0.4 + 0.9 * i)))

    def content(self, t):
        return self.bg.frame(t)

    def overlays(self, layer, t):
        super().overlays(layer, t)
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


class TitleCard2(TitleCard):
    """Title over art: wipe reveal, a light sweep across the letters, a gold
    rule drawn out from the centre, embers. Pair with trans: flare out."""

    def overlays(self, layer, t):
        Shot.overlays(self, layer, t)
        k = self.k
        total_h = sum(s.shape[0] - 2 * p for s, p, _ in self.items)
        y = self.H / 2 - total_h / 2 + self.s.get("y_offset", 0) * k
        glint_t = self.T(self.s.get("glint_t", 2.4))
        for i, (spr, pad, t0) in enumerate(self.items):
            t0 = self.T(t0)
            p = fx.ramp(t, t0, 0.9)
            x = self.W / 2 - (spr.shape[1] - 2 * pad) / 2
            if p > 0:
                s = _wipe(spr, p, soft=0.18)
                # Letters rise 14 px as they appear.
                layer.blit(s, x - pad, y - pad + (1 - fx.smooth(p)) * 14 * k)
                gp = (t - glint_t - 0.15 * i) / 0.9
                if 0 < gp < 1:
                    g = _glint(spr, gp)
                    y0, x0 = int(round(y - pad)), int(round(x - pad))
                    hh, ww = g.shape[:2]
                    region = layer.a[y0:y0 + hh, x0:x0 + ww].astype(np.float32)
                    region[..., :3] += g[:region.shape[0], :region.shape[1], :3] * 0.9
                    layer.a[y0:y0 + hh, x0:x0 + ww] = np.clip(region, 0, 255).astype(np.uint8)
            y += spr.shape[0] - 2 * pad
            if i == 0 and self.s.get("rule", True):
                rp = fx.ramp(t, self.T(self.s.get("rule_t", 1.6)), 0.9)
                if rp > 0:
                    half = 360 * k * rp
                    yy = y + 10 * k
                    layer.line((self.W / 2 - half, yy), (self.W / 2 + half, yy), PAL["gold"], max(2, int(2 * k)))
                    layer.dot(self.W / 2, yy, 4 * k, PAL["gold"])
                y += 26 * k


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
        title = L(spec.get("title", " "), self.lang)
        sub = L(spec.get("sub"), self.lang)
        lines = [(title, "brush", 76 * k, PAL["cream"], int(10 * k))]
        if sub:
            lines.append((sub, "smallcaps_semi", 32 * k, PAL["gold"], 0))
        self.text_spr, self.text_pad = D.sprite_from_pil(D.text_block(lines, w_max=int(760 * k)), radius=int(9 * k), alpha=190)

    def content(self, t):
        frame = self.bg.frame(t)
        k = self.k
        u = t / max(self.length, 1e-6)
        z = 1.0 + 0.05 * fx.ease_io(u)
        ih, iw = self.pimg.shape[:2]
        cw, ch = int(self.pw / z), int(self.ph / z)
        cx, cy = iw // 2, ih // 2 - int(0.04 * ih * u)
        crop = self.pimg[max(0, cy - ch // 2):cy - ch // 2 + ch, max(0, cx - cw // 2):cx - cw // 2 + cw]
        crop = cv2.resize(crop, (self.pw, self.ph), interpolation=cv2.INTER_CUBIC)
        side = self.s.get("side", "right")
        x0 = int(self.W - self.s.get("margin", 230) * k - self.pw) if side == "right" else int(self.s.get("margin", 230) * k)
        y0 = int((self.H - self.ph) / 2)
        enter = ease_out(t / 0.8) if self.s.get("slide", False) else 1.0
        x0 += int((1 - enter) * 300 * k * (1 if side == "right" else -1))
        sh = np.zeros((self.H, self.W), np.float32)
        cv2.rectangle(sh, (x0 + int(10 * k), y0 + int(14 * k)), (x0 + self.pw + int(10 * k), y0 + self.ph + int(14 * k)), 1.0, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), 18 * k)
        frame = (frame.astype(np.float32) * (1 - 0.6 * sh[..., None])).astype(np.uint8)
        b = int(6 * k)
        X0, X1 = max(0, x0 - b), min(self.W, x0 + self.pw + b)
        cv2.rectangle(frame, (X0, y0 - b), (X1 - 1, y0 + self.ph + b - 1), PAL["gold"], -1)
        xa, xb = max(0, x0), min(self.W, x0 + self.pw)
        if xb > xa:
            frame[y0:y0 + self.ph, xa:xb] = crop[:, xa - x0:xb - x0]
        return frame

    def overlays(self, layer, t):
        k = self.k
        side = self.s.get("side", "right")
        p = fx.ramp(t, self.T(self.s.get("text_t", 0.5)), 1.0)
        tw = self.text_spr.shape[1] - 2 * self.text_pad
        th = self.text_spr.shape[0] - 2 * self.text_pad
        x = 200 * k if side == "right" else self.W - 200 * k - tw
        y = self.H / 2 - th / 2 + self.s.get("text_dy", 0) * k
        if p > 0 and self.s.get("show_title", True):
            layer.blit(_wipe(self.text_spr, p), x - self.text_pad, y - self.text_pad)
        super().overlays(layer, t)


class QuoteCard(Shot):
    """Quoted or paraphrased text over a dark blurred background, gold rule at left."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        k = self.k
        q = L(spec["text"], self.lang)
        lines = [(q, "serif_italic", spec.get("size", 50) * k, PAL["cream"], int(26 * k))]
        if spec.get("by"):
            lines.append((L(spec["by"], self.lang), "smallcaps", 32 * k, PAL["gold"], int(8 * k)))
        if spec.get("note"):
            lines.append((L(spec["note"], self.lang), "serif_italic", 25 * k, PAL["plaque_sub"], 0))
        self.spr, self.pad = D.sprite_from_pil(D.text_block(lines, w_max=int(spec.get("w_max", 1250) * k)), radius=int(9 * k), alpha=200)

    def content(self, t):
        return self.bg.frame(t)

    def overlays(self, layer, t):
        super().overlays(layer, t)
        k = self.k
        th = self.spr.shape[0] - 2 * self.pad
        x, y = self.s.get("x", 330) * k, self.H / 2 - th / 2 + self.s.get("y_offset", 0) * k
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
            spr, pad, w, h = D.plaque_sprite(title, sub, k * n.get("scale", 1.0), tuple(n["color"]) if n.get("color") else None)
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

        def exit_dist(n):
            hw, hh = n["w"] / 2 + 14 * self.k, n["h"] / 2 + 14 * self.k
            return min(hw / abs(ux) if ux else 1e9, hh / abs(uy) if uy else 1e9)

        return (ax + ux * exit_dist(a), ay + uy * exit_dist(a)), (bx - ux * exit_dist(b), by - uy * exit_dist(b))

    def overlays(self, layer, t):
        super().overlays(layer, t)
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


class StingCard(Shot):
    """Fast split-strip montage with exposure flashes (title sequence).

    Each `cut` seconds the layout switches between 1, 2 and 3 horizontal bands
    separated by black gaps; each band shows a different image panning in
    alternating directions. Every cut fires a warm exposure flash.
    """

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        k = self.k
        self.cut = spec.get("cut", 0.36)
        self.pattern = spec.get("pattern", [1, 2, 3, 2, 1, 3, 2, 1])
        self.imgs = []
        for p in spec["images"]:
            im = Image.open(ROOT / p).convert("RGB")
            tw = int(self.W * 1.3)
            th = int(tw * im.height / im.width)
            if th < self.H:
                th = self.H
                tw = int(th * im.width / im.height)
            self.imgs.append(np.asarray(im.resize((tw, th), Image.LANCZOS)))
        self.gap = int(spec.get("gap", 14) * k)

    def content(self, t):
        W, H = self.W, self.H
        i = int(t / self.cut)
        u = (t % self.cut) / self.cut
        nb = self.pattern[i % len(self.pattern)]
        frame = np.zeros((H, W, 3), np.uint8)
        bh = (H - self.gap * (nb - 1)) // nb
        for b in range(nb):
            img = self.imgs[(i * 3 + b * 5) % len(self.imgs)]
            ih, iw = img.shape[:2]
            span = iw - W
            d = 1 if (i + b) % 2 == 0 else -1
            off = int(span * (0.5 + d * (u - 0.5) * 0.8))
            y_src = max(0, (ih - bh) // 2 + int((b - (nb - 1) / 2) * bh * 0.25))
            y_src = min(y_src, ih - bh)
            y_dst = b * (bh + self.gap)
            frame[y_dst:y_dst + bh] = img[y_src:y_src + bh, off:off + W]
        return frame

    def post(self, x, t):
        e = math.exp(-(t % self.cut) / 0.07) * self.s.get("flash", 0.75)
        if e > 0.01:
            warm = np.array([1.0, 0.86, 0.62], np.float32)
            x = 1 - (1 - x) * (1 - e * warm)
        return x


class SlotCard(Shot):
    """Placeholder for art that does not exist yet. Deliberately obvious."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        k = self.k
        lines = [("AI ART SLOT · " + spec["slot"], "smallcaps", 40 * k, PAL["gold"], int(14 * k)),
                 (L(spec["brief"], self.lang), "serif_italic", 32 * k, PAL["cream"], 0)]
        self.spr, self.pad = D.sprite_from_pil(D.text_block(lines, w_max=int(1300 * k)), shadow=False)

    def content(self, t):
        return card_texture(self.W, self.H, (44, 48, 54)).copy()

    def overlays(self, layer, t):
        layer.blit(self.spr, self.W / 2 - self.spr.shape[1] / 2, self.H / 2 - self.spr.shape[0] / 2)


class BlackCard(Shot):
    def content(self, t):
        return np.zeros((self.H, self.W, 3), np.uint8)


class BrandShot(Shot):
    """ATLAS NOIR logo sting: Africa traced in gold inside a compass ring,
    wordmark with light sweep, tagline, embers. About 4 s."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        from . import brand as B
        self.B = B
        k = self.k
        self.word, self.wpad = B.wordmark_sprite(B.BRAND["name"], int(118 * k), B.BRAND["bone"])
        tag = B.BRAND["tagline"][self.lang]
        img = D.text_block([(tag, "smallcaps", 50 * k, (232, 196, 116), 0)], align="center")
        self.tag, self.tpad = D.sprite_from_pil(img, radius=int(6 * k), alpha=170)

    def content(self, t):
        return card_texture(self.W, self.H, (20, 19, 18)).copy()

    def overlays(self, layer, t):
        k = self.k
        cx, cy, r = self.W / 2, 405 * k, 215 * k
        self.B.draw_emblem(layer, k, cx, cy, r, t, t0=0.1)
        p = fx.ramp(t, 1.5, 0.8)
        if p > 0:
            ww = self.word.shape[1] - 2 * self.wpad
            x, y = cx - ww / 2 - self.wpad, 700 * k - self.wpad
            layer.blit(_wipe(self.word, p, soft=0.2), x, y + (1 - fx.smooth(p)) * 16 * k)
            gp = (t - 2.3) / 0.8
            if 0 < gp < 1:
                g = _glint(self.word, gp)
                y0, x0 = int(round(y)), int(round(x))
                hh, ww2 = g.shape[:2]
                reg = layer.a[y0:y0 + hh, x0:x0 + ww2].astype(np.float32)
                reg[..., :3] += g[:reg.shape[0], :reg.shape[1], :3]
                layer.a[y0:y0 + hh, x0:x0 + ww2] = np.clip(reg, 0, 255).astype(np.uint8)
        tp = fx.ramp(t, 2.4, 0.7)
        if tp > 0:
            tw = self.tag.shape[1] - 2 * self.tpad
            layer.blit(self.tag, cx - tw / 2 - self.tpad, 850 * k - self.tpad, tp)
        super().overlays(layer, t)


class RankCard(Shot):
    """Countdown card: huge stamped numeral, entry name, country; over a dimmed image."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.bg = _BlurBg(self, spec)
        k = self.k
        from . import brand as B
        self.num, self.npad = D.sprite_from_pil(
            D.text_block([("#" + str(spec["rank"]), "display", 300 * k, B.BRAND["gold"], 0)]), radius=int(14 * k), alpha=200)
        lines = [(L(spec["title"], self.lang), "display", 74 * k, PAL["cream"], int(12 * k))]
        if spec.get("sub"):
            lines.append((L(spec["sub"], self.lang), "smallcaps", 40 * k, B.BRAND["gold"], 0))
        self.txt, self.tpad = D.sprite_from_pil(D.text_block(lines, w_max=int(1000 * k)), radius=int(10 * k), alpha=190)

    def content(self, t):
        return self.bg.frame(t)

    def overlays(self, layer, t):
        k = self.k
        u = t / 0.3
        spr = self.num
        op = 1.0
        if u < 1:
            s = 1 + 0.5 * (1 - ease_out(u))
            spr = cv2.resize(spr, (int(spr.shape[1] * s), int(spr.shape[0] * s)), interpolation=cv2.INTER_LINEAR)
            op = fx.smooth(u * 1.4)
        nw, nh = self.num.shape[1] - 2 * self.npad, self.num.shape[0] - 2 * self.npad
        cx, cy = 150 * k + nw / 2, self.H / 2
        layer.blit(spr, cx - spr.shape[1] / 2, cy - spr.shape[0] / 2, op)
        p = fx.ramp(t, 0.45, 0.8)
        if p > 0:
            th = self.txt.shape[0] - 2 * self.tpad
            x = 150 * k + nw + 70 * k
            layer.blit(_wipe(self.txt, p), x - self.tpad, self.H / 2 - th / 2 - self.tpad)
            layer.line((x - 30 * k, self.H / 2 - th / 2), (x - 30 * k, self.H / 2 - th / 2 + th * fx.smooth(p)),
                       PAL["gold"], max(3, int(4 * k)))
        super().overlays(layer, t)


COMPONENTS = {
    "map": MapShot,
    "image": MapShot,
    "title": TitleCard,
    "title2": TitleCard2,
    "portrait": PortraitCard,
    "quote": QuoteCard,
    "flow": FlowCard,
    "sting": StingCard,
    "slot": SlotCard,
    "black": BlackCard,
    "brand": BrandShot,
    "rank": RankCard,
}


from .modern import MODERN  # noqa: E402
COMPONENTS.update(MODERN)
