"""ATLAS NOIR 'modern' look: CNBC Make It-style explainer components.

Design rules:
- Flat solid backgrounds (ink / paper / amber) or clean full-bleed images.
  No vignette, grain, sepia, textures, decorative rules or leader lines.
- Type: Libre Franklin (heavy, for headlines, numbers, labels) and Newsreader
  (only for retyped news headlines and quotations).
- Kinetic text: words build in sync with narration; key words get a solid
  amber highlight block (mark them with *asterisks* in the shot list).
- Numbers count up. Data is shown, not described.
- One accent colour (amber). Everything else is ink, paper or grey.

Components (all accept the usual `overlays`, `caption`, timing stretch):
  m_text     kinetic headline lines; optional `object` cut-out on the right,
             or `bg_image` behind a dark scrim
  m_number   big count-up numeral + label; optional `object`
  m_doc      retyped news-clip card with highlighted phrase and source line
  m_chapter  countdown chapter card (big number + title)
  m_dots     dot-grid "k of N" data visual
  m_locator  quick locator map (Africa, highlighted country)
  m_brand    2-second ATLAS NOIR logo
"""
import math
import re
from functools import lru_cache

import cv2
import numpy as np
import shapefile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import draw as D
from . import fx
from .components import L, Shot, ease_out, get_base
from .config import FONT_DIR, NE_DIR, ROOT

INK = (17, 18, 20)
PAPER = (245, 243, 238)
AMBER = (240, 161, 46)
GREY = (128, 128, 130)
GREY_L = (200, 198, 192)
BGS = {"ink": INK, "paper": PAPER, "amber": AMBER}
HL_TEXT = INK
RED = (222, 62, 50)


def set_palette(p):
    """Per-episode colours: {ink, paper, accent, hl_text}. Mutates module globals (one episode per process)."""
    global INK, PAPER, AMBER, HL_TEXT, BGS
    if not p:
        return
    INK = tuple(p.get("ink", INK))
    PAPER = tuple(p.get("paper", PAPER))
    AMBER = tuple(p.get("accent", AMBER))
    HL_TEXT = tuple(p.get("hl_text", INK))
    BGS = {"ink": INK, "paper": PAPER, "amber": AMBER}


def fg_for(bg):
    return INK if bg in ("paper", "amber") else PAPER


# ------------------------------------------------------------------ type
@lru_cache(maxsize=64)
def mfont(kind, size, wght=700):
    path = {"sans": "librefranklin_LibreFranklin.ttf", "serif": "newsreader_Newsreader.ttf",
            "display": "bebasneue_Regular.ttf"}[kind]
    f = ImageFont.truetype(str(FONT_DIR / path), int(size))
    try:
        vals = []
        for a in f.get_variation_axes():
            n = a["name"] if isinstance(a["name"], str) else a["name"].decode()
            n = n.lower()
            if n.startswith("weight"):
                vals.append(wght)
            elif n.startswith("optical"):
                vals.append(min(max(size, a["minimum"]), a["maximum"]))
            else:
                vals.append(a["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f


@lru_cache(maxsize=512)
def word_sprite(text, kind, size, wght, color):
    f = mfont(kind, size, wght)
    b = f.getbbox(text)
    asc, desc = f.getmetrics()
    w = max(1, b[2] - b[0] + 8)
    img = Image.new("RGBA", (w, asc + desc + 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((4 - b[0], 4), text, font=f, fill=D.rgba(color))
    return D.premul(img), w - 8, asc + desc


def parse_marked(text):
    """'As a *loan*.' -> [('As', False), ('a', False), ('loan.', True)]"""
    out, hl = [], False
    for tok in re.split(r"(\*)", text):
        if tok == "*":
            hl = not hl
            continue
        for w in tok.split():
            out.append((w, hl))
    return out


class KineticBlock:
    """Lays out marked lines of words; draws them building word by word."""

    def __init__(self, lines, size, k, color, kind="sans", wght=800, align="left", x=110, y_center=540,
                 hl_color=None, hl_text=None, max_w=None, line_gap=1.12):
        self.k, self.color, self.align = k, color, align
        self.hl_color, self.hl_text = hl_color or AMBER, hl_text or HL_TEXT
        self.items = []  # (word, hl, x, y, w, h, t0)
        sp = mfont(kind, size * k, wght).getlength(" ")
        lh = size * k * line_gap
        rows = []
        for ln in lines:
            words = parse_marked(ln["text"])
            widths = [word_sprite(w, kind, size * k, wght, color)[1] for w, _ in words]
            rows.append((ln, words, widths, sum(widths) + sp * (len(words) - 1)))
        total_h = lh * len(rows)
        y = y_center * k - total_h / 2
        for ln, words, widths, rw in rows:
            x0 = x * k if align == "left" else (1920 * k - rw) / 2
            t = ln.get("t", 0.0)
            dt = ln.get("dt", 0.07)
            cx = x0
            for i, ((w, hl), ww) in enumerate(zip(words, widths)):
                self.items.append([w, hl, cx, y, ww, lh, t + i * dt, kind, size * k, wght])
                cx += ww + sp
            y += lh
        self.bottom = y

    def draw(self, layer, t, T):
        k = self.k
        # highlight blocks first (behind text), merged across adjacent highlighted words
        spans, cur = [], None
        for it in self.items:
            if it[1]:
                if cur and abs(cur[1] - it[3]) < 1 and it[2] - (cur[2]) < 40 * k:
                    cur[2] = it[2] + it[4]
                    cur[3] = max(cur[3], it[6])
                else:
                    cur = [it[2], it[3], it[2] + it[4], it[6], it[5]]
                    spans.append(cur)
            else:
                cur = None
        for x0, y, x1, t_last, lh in spans:
            p = ease_out((t - T(t_last) - 0.15) / 0.28)
            if p > 0:
                pad = 12 * k
                top, bot = y + lh * 0.06, y + lh * 0.98
                layer.poly_fill([(x0 - pad, top), (x0 - pad + (x1 - x0 + 2 * pad) * p, top),
                                 (x0 - pad + (x1 - x0 + 2 * pad) * p, bot), (x0 - pad, bot)], self.hl_color, 255)
        for w, hl, x, y, ww, lh, t0, kind, size, wght in self.items:
            e = ease_out((t - T(t0)) / 0.32)
            if e <= 0:
                continue
            on_hl = hl and t > T(max(s[3] for s in spans if s[0] - 30 * k <= x <= s[2])) + 0.2 if hl and spans else False
            col = self.hl_text if on_hl else self.color
            spr = word_sprite(w, kind, size, wght, col)[0]
            layer.blit(spr, x - 4, y + (1 - e) * 22 * k, min(1.0, e * 1.4))


class MShot(Shot):
    """Modern shell: solid background or image, no grade/vignette by default."""

    def __init__(self, spec, ctx):
        set_palette(ctx.get("palette"))
        spec = {"grade": False, "vignette": False, **spec}
        super().__init__(spec, ctx)
        self.bgname = spec.get("bg", "ink")
        self.bgimg = None
        if spec.get("bg_image"):
            im = Image.open(ROOT / spec["bg_image"]).convert("RGB")
            s = max(self.W * 1.15 / im.width, self.H * 1.15 / im.height)
            im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
            a = np.asarray(im, np.float32)
            if spec.get("bg_blur"):
                a = cv2.GaussianBlur(a, (0, 0), spec["bg_blur"] * self.k)
            a *= spec.get("bg_dim", 0.38)
            self.bgimg = a.astype(np.uint8)

    def content(self, t):
        if self.bgimg is not None:
            u = t / max(self.length, 1e-6)
            ih, iw = self.bgimg.shape[:2]
            z = 1.0 + 0.06 * fx.ease_io(u)
            cw, ch = int(iw / 1.15 / z), int(ih / 1.15 / z)
            x0, y0 = (iw - cw) // 2, (ih - ch) // 2
            return cv2.resize(self.bgimg[y0:y0 + ch, x0:x0 + cw], (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        return np.full((self.H, self.W, 3), BGS.get(self.bgname, INK), np.uint8)

    def chrome(self, layer, t):
        cap = L(self.s.get("caption"), self.lang)
        if cap:
            spr = caption_sprite(cap, self.k, self.s.get("caption_dark", self.bgname == "paper" and self.bgimg is None))
            layer.blit(spr, 64 * self.k, self.H - 58 * self.k, 0.95 * fx.ramp(t, 0.3, 0.5))

    def draw_object(self, layer, t, cx=1480, cy=540, size=560):
        if not self.s.get("object"):
            return
        spr, w, h = object_sprite(self.s["object"], int(size * self.k), self.bgname == "paper")
        e = ease_out(t / 0.6)
        s_ = 1 + 0.04 * fx.ease_io(t / max(self.length, 1e-6))
        if s_ != 1:
            spr2 = cv2.resize(spr, (int(spr.shape[1] * s_), int(spr.shape[0] * s_)), interpolation=cv2.INTER_LINEAR)
        else:
            spr2 = spr
        layer.blit(spr2, cx * self.k - spr2.shape[1] / 2 + (1 - e) * 80 * self.k, cy * self.k - spr2.shape[0] / 2, min(1, e * 1.3))


@lru_cache(maxsize=32)
def caption_sprite(text, k, dark=False):
    f = mfont("sans", 17 * k, 500)
    b = f.getbbox(text)
    img = Image.new("RGBA", (b[2] - b[0] + 20, b[3] - b[1] + 16), (0, 0, 0, 0))
    col = (90, 90, 92, 255) if dark else (235, 235, 232, 235)
    ImageDraw.Draw(img).text((10 - b[0], 8 - b[1]), text, font=f, fill=col)
    if not dark:
        sh = img.split()[3].filter(ImageFilter.GaussianBlur(3))
        base = Image.new("RGBA", img.size, (0, 0, 0, 0))
        base.putalpha(sh.point(lambda v: v * 160 // 255))
        base.alpha_composite(img)
        img = base
    return D.premul(img)


@lru_cache(maxsize=16)
def object_sprite(path, size, light_bg):
    im = Image.open(ROOT / path).convert("RGBA")
    im.thumbnail((size, size), Image.LANCZOS)
    pad = size // 8
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
    sh.putalpha(im.split()[3].point(lambda v: v * (90 if light_bg else 150) // 255))
    out.alpha_composite(sh, (pad + size // 60, pad + size // 30))
    out = out.filter(ImageFilter.GaussianBlur(size // 40))
    out.alpha_composite(im, (pad, pad))
    return D.premul(out), im.width, im.height


# ================================================================= components
class MText(MShot):
    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        k = self.k
        has_obj = bool(spec.get("object"))
        color = fg_for(self.bgname) if self.bgimg is None else PAPER
        self.block = KineticBlock(
            [{"text": L(l["text"], self.lang), "t": l.get("t", 0.2 + 0.6 * i), "dt": l.get("dt", 0.07)}
             for i, l in enumerate(spec["lines"])],
            spec.get("size", 92 if has_obj else 120), k, color, wght=spec.get("weight", 800),
            align=spec.get("align", "left" if has_obj else "center"), x=spec.get("x", 110),
            y_center=spec.get("y", 540))
        self.kicker = None
        if spec.get("kicker"):
            kc = AMBER if self.bgname != "amber" else INK
            self.kicker = word_sprite(L(spec["kicker"], self.lang).upper(), "sans", 24 * k, 700, kc)

    def overlays(self, layer, t):
        self.draw_object(layer, t)
        if self.kicker:
            spr, w, h = self.kicker
            x = self.s.get("x", 110) * self.k if self.block.align == "left" else (self.W - w) / 2
            y0 = min(it[3] for it in self.block.items) - 50 * self.k
            layer.blit(spr, x - 4, y0, fx.ramp(t, 0.05, 0.3))
        self.block.draw(layer, t, self.T)
        super().overlays(layer, t)


class MNumber(MShot):
    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        self.fg = fg_for(self.bgname) if self.bgimg is None else PAPER

    def overlays(self, layer, t):
        k = self.k
        self.draw_object(layer, t)
        has_obj = bool(self.s.get("object"))
        t0 = self.T(self.s.get("t", 0.2))
        dur = self.s.get("count", 1.1)
        v = self.s["value"]
        v0 = self.s.get("from", 0)
        e = (1.0 if t >= t0 else 0.0) if dur <= 0 else ease_out((t - t0) / dur)
        cur = v0 + (v - v0) * e
        dec = self.s.get("decimals", 0)
        num = f"{abs(cur):,.{dec}f}" if dec else f"{int(round(abs(cur))):,}"
        sign = "−" if cur < 0 else ""
        txt = f"{sign}{L(self.s.get('prefix', ''), self.lang)}{num}{L(self.s.get('suffix', ''), self.lang)}"
        if self.s.get("no_comma"):
            txt = txt.replace(",", "")
        size = self.s.get("size", 300) * k
        col = {"red": RED, "white": PAPER}.get(self.s.get("color"), AMBER if self.bgname != "amber" else INK)
        spr, w, h = word_sprite(txt, "sans", size, 800, col)
        x = (110 * k) if has_obj else (self.W - w) / 2
        y = self.H / 2 - h * 0.62
        layer.blit(spr, x - 4, y, min(1, ease_out((t - t0) / 0.3) * 1.2))
        lab = L(self.s.get("label"), self.lang)
        if lab:
            blk = KineticBlock([{"text": lab, "t": self.s.get("label_t", 0.8)}], self.s.get("label_size", 46), k, self.fg,
                               wght=600, align="left" if has_obj else "center", x=110, y_center=(y + h * 0.95) / k + 40)
            blk.draw(layer, t, self.T)
        super().overlays(layer, t)


class MDoc(MShot):
    """Retyped news clip: source, headline (serif), date; a phrase gets an amber highlight sweep."""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)
        k = self.k
        self.card_w = int(1600 * k)
        head = L(spec["headline"], self.lang)
        self.block = KineticBlock(self._wrap(head, 92 * k, self.card_w - 140 * k), 92, k, INK, kind="serif", wght=500,
                                  align="left", x=(1920 - 1600) / 2 + 70, y_center=570, hl_color=(250, 214, 150),
                                  hl_text=INK, line_gap=1.2)
        for it in self.block.items:  # show headline at once; highlight sweeps later
            it[6] = -10
            if it[1]:
                it[6] = spec.get("hl_t", 1.2)
        self.src = word_sprite(L(spec["source"], self.lang).upper(), "sans", 30 * k, 800, RED)
        self.date = word_sprite(L(spec.get("doc_date", ""), self.lang), "sans", 28 * k, 500, GREY) if spec.get("doc_date") else None

    def _wrap(self, text, size, maxw):
        f = mfont("serif", size, 500)
        lines, cur = [], ""
        for w in text.split():
            test = (cur + " " + w).strip()
            if f.getlength(test.replace("*", "")) > maxw and cur:
                lines.append(cur)
                cur = w
            else:
                cur = test
        lines.append(cur)
        # keep highlight markers balanced per line
        out, open_ = [], False
        for ln in lines:
            s = ("*" if open_ else "") + ln
            if s.count("*") % 2:
                s += "*"
                open_ = True
            else:
                open_ = False
            out.append({"text": s, "t": -10})
        return out

    def overlays(self, layer, t):
        k = self.k
        e = ease_out(t / 0.45)
        top = min(it[3] for it in self.block.items) - 110 * k
        bot = self.block.bottom + 90 * k
        x0 = (self.W - self.card_w) / 2
        dy = (1 - e) * 60 * k
        sh = D.Layer(self.W, self.H)
        sh.poly_fill([(x0 + 8, top + 14 + dy), (x0 + self.card_w + 8, top + 14 + dy),
                      (x0 + self.card_w + 8, bot + 14 + dy), (x0 + 8, bot + 14 + dy)], (0, 0, 0), 90)
        sh.a = cv2.GaussianBlur(sh.a, (0, 0), 14 * k)
        layer.merge(sh, e)
        tmp = D.Layer(self.W, self.H)
        tmp.poly_fill([(x0, top + dy), (x0 + self.card_w, top + dy), (x0 + self.card_w, bot + dy), (x0, bot + dy)], (255, 255, 255), 255)
        spr, w, h = self.src
        tmp.blit(spr, x0 + 60 * k - 4, top + 44 * k + dy)
        if self.date:
            spr, w, h = self.date
            tmp.blit(spr, x0 + self.card_w - 60 * k - w - 4, top + 44 * k + dy)
        sub = D.Layer(self.W, self.H)
        self.block.draw(sub, t, self.T)
        if dy:
            sub.a = np.roll(sub.a, int(dy), axis=0)
        tmp.merge(sub, 1.0)
        layer.merge(tmp, min(1, e * 1.3))
        super().overlays(layer, t)


class MChapter(MShot):
    def __init__(self, spec, ctx):
        spec = {"bg": "amber", **spec}
        super().__init__(spec, ctx)
        k = self.k
        self.num = word_sprite(str(spec["rank"]), "sans", 460 * k, 900, INK)
        nx = 120 + self.num[1] / k + 70
        self.title = KineticBlock([{"text": L(spec["title"], self.lang), "t": 0.35, "dt": 0.06}], 104, k, INK, wght=800,
                                  align="left", x=nx, y_center=495)
        self.sub = KineticBlock([{"text": L(spec.get("sub", ""), self.lang), "t": 0.7, "dt": 0.04}], 44, k, INK, wght=500,
                                align="left", x=nx + 4, y_center=605) if spec.get("sub") else None

    def overlays(self, layer, t):
        k = self.k
        spr, w, h = self.num
        e = ease_out(t / 0.45)
        layer.blit(spr, 120 * k - (1 - e) * 260 * k, self.H / 2 - h * 0.6, min(1, e * 1.5))
        self.title.draw(layer, t, self.T)
        if self.sub:
            self.sub.draw(layer, t, self.T)
        super().overlays(layer, t)


def _plane(layer, cx, cy, s, col, alpha):
    """Top-view airliner silhouette (drawn, not a logo), nose up; s = length in px."""
    P = [(0, -0.5), (0.045, -0.42), (0.05, -0.08), (0.5, 0.1), (0.5, 0.16), (0.05, 0.08), (0.045, 0.3),
         (0.19, 0.42), (0.19, 0.47), (0.0, 0.43), (-0.19, 0.47), (-0.19, 0.42), (-0.045, 0.3), (-0.05, 0.08),
         (-0.5, 0.16), (-0.5, 0.1), (-0.05, -0.08), (-0.045, -0.42)]
    layer.poly_fill([(cx + x * s, cy + y * s) for x, y in P], col, alpha)


class MDots(MShot):
    def overlays(self, layer, t):
        if self.s.get("icon") == "plane":
            return self._planes(layer, t)
        k = self.k
        n, hi = self.s["total"], self.s.get("highlight", 1)
        cols = self.s.get("cols", 15)
        gap, r = 40 * k, 14 * k
        rows = math.ceil(n / cols)
        gx = self.W - 110 * k - cols * gap
        gy = self.H / 2 - rows * gap / 2
        for i in range(n):
            ti = 0.1 + 0.9 * i / n
            e = ease_out((t - self.T(ti)) / 0.25)
            if e <= 0:
                continue
            cx, cy = gx + (i % cols) * gap + gap / 2, gy + (i // cols) * gap + gap / 2
            if i < hi and t > self.T(self.s.get("hl_t", 1.4)):
                pe = ease_out((t - self.T(self.s.get("hl_t", 1.4))) / 0.3)
                rr = r * (1 + 0.5 * (1 - pe))
                layer.dot(cx, cy, rr, AMBER, dark=AMBER)
            else:
                cv2.circle(layer.a, (int(cx * 16), int(cy * 16)), int(r * e * 16), (70, 70, 74, 255), max(1, int(2 * k)), cv2.LINE_AA, 4)
                layer.used = True
        big = word_sprite(f"{hi}", "sans", 260 * k, 800, AMBER)
        of = word_sprite(L({"en": f"of {n}", "fr": f"sur {n}"}, self.lang), "sans", 110 * k, 300, PAPER)
        e = ease_out((t - self.T(self.s.get("hl_t", 1.4))) / 0.35)
        if e > 0:
            layer.blit(big[0], 110 * k - 4, self.H / 2 - big[2] * 0.75, e)
            layer.blit(of[0], 110 * k + big[1] + 30 * k, self.H / 2 - of[2] * 0.2, e)
        lab = L(self.s.get("label"), self.lang)
        if lab:
            KineticBlock([{"text": lab, "t": self.s.get("label_t", 2.0)}], 36, k, GREY_L, wght=500, align="left",
                         x=114, y_center=self.H / 2 / k + 150).draw(layer, t, self.T)
        super().overlays(layer, t)


def _planes(self, layer, t):
    """n aircraft in a grid on the right; the `highlight` ones turn amber at hl_t ("unavailable")."""
    k = self.k
    n, hi = self.s["total"], self.s.get("highlight", 1)
    cols = self.s.get("cols", 3)
    s, gap = 190 * k, 250 * k
    rows = math.ceil(n / cols)
    gx = self.W - 140 * k - cols * gap
    gy = self.H / 2 - rows * gap / 2 + 30 * k
    hl = self.T(self.s.get("hl_t", 1.4))
    order = self.s.get("grounded", list(range(n - hi, n)))
    for i in range(n):
        e = ease_out((t - self.T(0.1 + 0.5 * i / n)) / 0.3)
        if e <= 0:
            continue
        cx, cy = gx + (i % cols) * gap + gap / 2, gy + (i // cols) * gap + gap / 2
        if i in order and t > hl:
            j = order.index(i)
            pe = ease_out((t - hl - 0.35 * j) / 0.4)
            col = tuple(int(PAPER[c] + (AMBER[c] - PAPER[c]) * pe) for c in range(3))
            _plane(layer, cx, cy, s * (1 - 0.06 * pe), col, int(255 * e))
        else:
            _plane(layer, cx, cy, s, PAPER, int(235 * e))
    e = ease_out((t - hl) / 0.35)
    if e > 0:
        big = word_sprite(f"{hi}", "sans", 260 * k, 800, AMBER)
        of = word_sprite(L({"en": f"of {n}", "fr": f"sur {n}"}, self.lang), "sans", 110 * k, 300, PAPER)
        layer.blit(big[0], 110 * k - 4, self.H / 2 - big[2] * 0.85, e)
        layer.blit(of[0], 110 * k + big[1] + 30 * k, self.H / 2 - of[2] * 0.3, e)
    lab = L(self.s.get("label"), self.lang)
    if lab:
        KineticBlock([{"text": lab, "t": self.s.get("label_t", 2.0)}], 40, k, GREY_L, wght=600, align="left",
                     x=114, y_center=self.H / 2 / k + 150).draw(layer, t, self.T)
    pct = L(self.s.get("pct"), self.lang)
    if pct:
        ep = ease_out((t - self.T(self.s.get("pct_t", 3.0))) / 0.35)
        if ep > 0:
            ps, pw, ph = word_sprite(pct, "sans", 46 * k, 800, AMBER)
            layer.blit(ps, 114 * k - 4, self.H / 2 + 220 * k, ep)
    MShot.overlays(self, layer, t)


MDots._planes = _planes


class MWaterfall(MShot):
    """Waterfall: a running total built step by step. items: [{label, value, text, t, kind, color}];
    kind "delta" floats from the running total, kind "total" is drawn from zero to the running total.
    Connectors show where each step starts. Values print only when a bar is complete."""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        fg = PAPER
        _head(self, layer, t, fg)
        items = self.s["items"]
        run, spans = 0.0, []
        for it in items:
            if it.get("kind") == "total":
                a, b = 0.0, (it["value"] if "value" in it else run)
                run = b
            else:
                a, b = run, run + it["value"]
                run = b
            spans.append((a, b))
        hi = max([max(a, b) for a, b in spans] + [0])
        lo = min([min(a, b) for a, b in spans] + [0])
        top, bot = 400 * k, self.H - 300 * k
        scale = (bot - top) / (hi - lo)
        Y = lambda v: top + (hi - v) * scale
        n = len(items)
        bw = min(220, 1300 / n) * k
        gap = (self.W - 300 * k - n * bw) / max(1, n - 1) if n > 1 else 0
        x = 150 * k
        layer.poly_fill([(150 * k, Y(0) - 2 * k), (self.W - 150 * k, Y(0) - 2 * k), (self.W - 150 * k, Y(0) + 2 * k),
                         (150 * k, Y(0) + 2 * k)], (120, 130, 150), int(255 * ease_out(t / 0.4)))
        prev_end = None
        for it, (a, b) in zip(items, spans):
            t0 = self.T(it.get("t", 0.4))
            e = ease_out((t - t0) / 0.6)
            if e > 0:
                if prev_end is not None:   # dashed connector from the previous bar's end
                    px, pv = prev_end
                    xx = px
                    while xx < x:
                        layer.line((xx, Y(pv)), (min(xx + 10 * k, x), Y(pv)), (150, 160, 180), thick=2, alpha=int(220 * e))
                        xx += 18 * k
                cur = a + (b - a) * e
                y0, y1 = sorted((Y(a), Y(cur)))
                tot = it.get("kind") == "total"
                v = b - a
                col = _COLS.get(it.get("color"), (PAPER if tot and b >= 0 else RED if v < 0 else (41, 184, 154)))
                if tot and b < 0 and not it.get("color"):
                    col = RED
                layer.poly_fill([(x, y0), (x + bw, y0), (x + bw, max(y1, y0 + 2 * k)), (x, max(y1, y0 + 2 * k))], col, 255)
                ls_ = L(it["label"], self.lang).split("\n")
                for j, ln in enumerate(ls_):
                    lsp, lw, lh = word_sprite(ln, "sans", 28 * k, 700 if tot else 600, fg if tot else (200, 206, 216))
                    layer.blit(lsp, x + (bw - lw) / 2, self.H - 205 * k + j * 36 * k, min(1, e * 2))
                ev = ease_out((t - t0 - 0.5) / 0.3)
                if ev > 0:
                    vs, vw, vh = word_sprite(L(it["text"], self.lang), "sans", 44 * k, 800, col if col != PAPER else PAPER)
                    vy = (min(Y(a), Y(b)) - vh - 12 * k) if (b >= a) else (max(Y(a), Y(b)) + 10 * k)
                    if tot and b < 0:
                        vy = Y(b) + 10 * k
                    layer.blit(vs, x + (bw - vw) / 2, vy, ev)
            prev_end = (x + bw, b)
            x += bw + gap
        super().overlays(layer, t)


_LOC = {}


def africa_locator(highlight, W, H):
    key = (tuple(highlight), W, H)
    if key in _LOC:
        return _LOC[key]
    r = shapefile.Reader(str(NE_DIR / "shp" / "ne_10m_admin_0_countries"))
    names = [f[0] for f in r.fields[1:]]
    S = 1.6  # render oversized for a slow push
    CW, CH = int(W * S), int(H * S)
    lon0, lon1, lat0, lat1 = -26, 62, -38, 40
    sc = min(CW / (lon1 - lon0), CH / (lat1 - lat0)) * 0.92
    ox = CW / 2 - (lon0 + lon1) / 2 * sc
    oy = CH / 2 + (lat0 + lat1) / 2 * sc
    img = Image.new("RGB", (CW, CH), PAPER)
    d = ImageDraw.Draw(img)
    pts_hl = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(names, sr.record))
        if rec.get("CONTINENT") != "Africa":
            continue
        p = np.asarray(sr.shape.points)
        idx = list(sr.shape.parts) + [len(p)]
        col = AMBER if rec["ISO_A3"] in highlight else (214, 210, 202)
        for i in range(len(idx) - 1):
            q = p[idx[i]:idx[i + 1]]
            poly = [(ox + x * sc, oy - y * sc) for x, y in q]
            if len(poly) > 2:
                d.polygon(poly, fill=col, outline=PAPER)
        if rec["ISO_A3"] in highlight:
            pts_hl.append(((sr.shape.bbox[0] + sr.shape.bbox[2]) / 2, (sr.shape.bbox[1] + sr.shape.bbox[3]) / 2))
    centre = (ox + np.mean([p[0] for p in pts_hl]) * sc, oy - np.mean([p[1] for p in pts_hl]) * sc) if pts_hl else (CW / 2, CH / 2)
    _LOC[key] = (np.asarray(img), centre, S, (ox, oy, sc))
    return _LOC[key]


class MLocator(MShot):
    def __init__(self, spec, ctx):
        spec = {"bg": "paper", **spec}
        super().__init__(spec, ctx)
        self.img, self.centre, self.S, self.proj = africa_locator(spec["highlight"], self.W, self.H)
        self.label = word_sprite(L(spec["label"], self.lang), "sans", 46 * self.k, 800, INK)

    def content(self, t):
        u = fx.ease_io(t / max(self.length, 1e-6))
        ih, iw = self.img.shape[:2]
        z0, z1 = 1 / self.S, (1 / self.S) * self.s.get("zoom", 0.55)  # <1 zooms in
        z = z0 + (z1 - z0) * u
        cw, ch = iw * z, ih * z
        fx_, fy_ = iw / 2 + (self.centre[0] - iw / 2) * u, ih / 2 + (self.centre[1] - ih / 2) * u
        x0 = min(max(fx_ - cw / 2, 0), iw - cw)
        y0 = min(max(fy_ - ch / 2, 0), ih - ch)
        self._view = (x0, y0, cw / self.W)
        M = np.float32([[1 / (cw / self.W), 0, -x0 / (cw / self.W)], [0, 1 / (cw / self.W), -y0 / (cw / self.W)]])
        return cv2.warpAffine(self.img, M, (self.W, self.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def overlays(self, layer, t):
        x0, y0, s = self._view
        cx, cy = (self.centre[0] - x0) / s, (self.centre[1] - y0) / s
        e = ease_out((t - self.T(self.s.get("label_t", 0.6))) / 0.35)
        if e > 0:
            spr, w, h = self.label
            layer.blit(spr, cx + 40 * self.k, cy - h / 2 - (1 - e) * 12, e)
        ox, oy, sc = self.proj
        cities = self.s.get("cities", [])
        pts = []
        for i, c in enumerate(cities):
            px, py = (ox + c["lon"] * sc - x0) / s, (oy - c["lat"] * sc - y0) / s
            pts.append((px, py))
            ec = ease_out((t - self.T(c.get("t", 1.0 + 0.4 * i))) / 0.35)
            if ec <= 0:
                continue
            layer.dot(px, py, 11 * self.k * ec, INK, dark=PAPER)
            ns, nw, nh = word_sprite(L(c["name"], self.lang), "sans", 38 * self.k, 800, INK)
            dx = 26 * self.k if c.get("side", "right") == "right" else -nw - 26 * self.k
            layer.blit(ns, px + dx, py - nh / 2, ec)
        if len(pts) == 2 and self.s.get("link"):
            el = ease_out((t - self.T(self.s.get("link_t", 2.2))) / 0.6)
            if el > 0:
                (ax, ay), (bx, by) = pts
                layer.line((ax, ay), (ax + (bx - ax) * el, ay + (by - ay) * el), INK, thick=4)
                if el > 0.95:
                    ls, lw, lh = word_sprite(L(self.s["link"], self.lang), "sans", 34 * self.k, 700, INK)
                    layer.blit(ls, (ax + bx) / 2 + 30 * self.k, (ay + by) / 2 - lh / 2, ease_out((t - self.T(self.s.get("link_t", 2.2)) - 0.6) / 0.3))
        super().overlays(layer, t)


class MBrand(MShot):
    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)
        self.slash = spec.get("mark") == "slash"
        if self.slash:  # MJF-style: yellow slash + wordmark
            self.word = word_sprite(spec.get("name", "MJF"), "sans", 150 * self.k, 900, PAPER)
            return
        from .brand import africa_mask
        m = africa_mask()
        h = int(150 * self.k)
        w = int(m.shape[1] * h / m.shape[0])
        a = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        icon = np.zeros((h, w, 4), np.float32)
        icon[..., :3] = np.array(AMBER, np.float32) * a[..., None]
        icon[..., 3] = a * 255
        self.icon = icon.astype(np.uint8)
        self.word = word_sprite("ATLAS NOIR", "sans", 96 * self.k, 800, PAPER)

    def overlays(self, layer, t):
        k = self.k
        if self.slash:
            spr, w, h = self.word
            sw = 40 * k
            total = sw + 34 * k + w
            x, yc = (self.W - total) / 2, self.H / 2
            e = ease_out(t / 0.35)  # slash draws upward
            if e > 0:
                x0, y0, x1, y1 = x + 6 * k, yc + h * 0.42, x + sw + 6 * k, yc - h * 0.42
                yt = y0 + (y1 - y0) * e
                xt = x0 + (x1 - x0) * e
                layer.poly_fill([(x0, y0), (x0 + 22 * k, y0), (xt + 22 * k, yt), (xt, yt)], (255, 205, 64), 255)
            we = ease_out((t - 0.22) / 0.45)
            if we > 0:
                layer.blit(spr, x + sw + 34 * k - (1 - we) * 50 * k, yc - h / 2, we)
            super().overlays(layer, t)
            return
        e = ease_out(t / 0.5)
        s = 0.6 + 0.4 * e + 0.06 * math.sin(min(1, t / 0.5) * math.pi)
        ic = cv2.resize(self.icon, (max(1, int(self.icon.shape[1] * s)), max(1, int(self.icon.shape[0] * s))))
        spr, w, h = self.word
        total = ic.shape[1] + 36 * k + w
        x = (self.W - total) / 2
        layer.blit(ic, x, self.H / 2 - ic.shape[0] / 2, min(1, e * 1.4))
        we = ease_out((t - 0.3) / 0.45)
        if we > 0:
            layer.blit(spr, x + ic.shape[1] + 36 * k - (1 - we) * 40 * k, self.H / 2 - h / 2, we)
        super().overlays(layer, t)


class MBars(MShot):
    """CNBC-style bar chart for a few reported values. Bars grow from a zero line
    (positive up, negative down); each bar's printed value appears only when its bar
    is complete, so no intermediate numbers ever flash on screen.
      title, note (source line), items: [{label, value, text, t}]"""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        fg = PAPER if self.bgname != "paper" else INK
        items = self.s["items"]
        vmax = max(abs(i["value"]) for i in items)
        # title
        ts, tw, th = word_sprite(L(self.s.get("title", ""), self.lang), "sans", 46 * k, 800, fg)
        layer.blit(ts, 150 * k, 110 * k, ease_out(t / 0.4))
        if self.s.get("subtitle"):
            ss, sw, sh = word_sprite(L(self.s["subtitle"], self.lang), "sans", 30 * k, 500, (170, 178, 192))
            layer.blit(ss, 150 * k, 110 * k + th + 10 * k, ease_out(t / 0.4))
        # geometry: zero line placed so the largest bar on each side fits
        top, bot = 420 * k, self.H - 250 * k
        pos = max([i["value"] for i in items if i["value"] > 0] + [0])
        neg = max([-i["value"] for i in items if i["value"] < 0] + [0])
        span = pos + neg
        zero = top + (bot - top) * pos / span
        scale = (bot - top) / span
        n = len(items)
        bw = (300 if n <= 2 else 240 if n == 3 else 200) * k
        gap = (260 if n <= 2 else 170 if n == 3 else 120) * k
        x = (self.W - (n * bw + (n - 1) * gap)) / 2
        layer.poly_fill([(150 * k, zero - 2 * k), (self.W - 150 * k, zero - 2 * k),
                         (self.W - 150 * k, zero + 2 * k), (150 * k, zero + 2 * k)], (120, 130, 150), int(255 * ease_out(t / 0.4)))
        for it in items:
            t0 = self.T(it.get("t", 0.4))
            e = ease_out((t - t0) / 0.7)
            if e > 0:
                v = it["value"]
                h = abs(v) * scale * e
                col = _COLS.get(it.get("color"), RED if v < 0 else AMBER)
                y0, y1 = (zero - h, zero) if v > 0 else (zero, zero + h)
                layer.poly_fill([(x, y0), (x + bw, y0), (x + bw, y1), (x, y1)], col, 255)
                # category label on the opposite side of the zero line
                ls, lw, lh = word_sprite(L(it["label"], self.lang), "sans", (40 if n <= 2 else 32) * k, 700, fg)
                ly = zero + 18 * k if v > 0 else zero - lh - 18 * k
                layer.blit(ls, x + (bw - lw) / 2, ly, min(1, e * 2))
                ev = ease_out((t - t0 - 0.6) / 0.3)
                if ev > 0:
                    vs, vw, vh = word_sprite(L(it["text"], self.lang), "sans", (76 if n <= 2 else 58) * k, 800,
                                             PAPER if it.get("color") == "grey" else col)
                    vy = y0 - vh - 16 * k if v > 0 else y1 + 12 * k
                    layer.blit(vs, x + (bw - vw) / 2, vy + (1 - ev) * 12 * k, ev)
            x += bw + gap
        if self.s.get("note"):
            ns, nw, nh = word_sprite(L(self.s["note"], self.lang), "sans", 24 * k, 500, (150, 158, 172))
            layer.blit(ns, 150 * k, self.H - 70 * k, ease_out(t / 0.4))
        super().overlays(layer, t)


MODERN = {"m_text": MText, "m_number": MNumber, "m_doc": MDoc, "m_chapter": MChapter,
          "m_dots": MDots, "m_locator": MLocator, "m_brand": MBrand}


# ============================================================ footage + CNBC overlays
class MClip(MShot):
    """A segment of real footage: src video, start `ss`, optional source `crop`
    [x0, y0, x1, y1] (to cut around burned-in text), slow push `zoom` [z0, z1], `speed`."""

    def __init__(self, spec, ctx):
        super().__init__(spec, ctx)
        # Decode with ffmpeg (frame-accurate seek). OpenCV's CAP_PROP_POS_MSEC can land on an
        # earlier keyframe while reporting the requested time, which showed the wrong shot
        # and put soundbites out of lip-sync.
        import subprocess
        src = str(ROOT / spec["src"])
        cap = cv2.VideoCapture(src)
        self.fps = cap.get(cv2.CAP_PROP_FPS) or 30
        self.sw, self.sh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        self.speed = spec.get("speed", 1.0)
        self.ss = spec.get("ss", 0.0)
        if spec.get("end"):  # never read past the end of the clean window, whatever the final duration
            self.speed = min(self.speed, (spec["end"] - self.ss) / max(spec.get("_dur", spec.get("dur", 10)), 0.1))
        dur = spec.get("_dur", spec.get("dur", 10)) * self.speed + 1.0
        self.proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-ss", f"{self.ss:.3f}", "-i", src, "-t", f"{dur:.3f}",
             "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.pos = int(math.floor(self.ss * self.fps + 1e-6))
        self.last = None
        self.prev = None
        self.crop = spec.get("crop")
        self.zoom = spec.get("zoom", [1.0, 1.06])

    def _frame_at(self, t):
        """Frame at source time ss + t*speed. In slow motion, neighbouring frames are blended
        so the picture glides instead of stuttering on duplicated frames."""
        f = (self.ss + t * self.speed) * self.fps
        want = int(math.floor(f + 1e-6))
        while self.last is None or self.pos <= want + 1:
            buf = self.proc.stdout.read(self.sw * self.sh * 3)
            if len(buf) < self.sw * self.sh * 3:
                break
            self.prev = self.last
            self.last = np.frombuffer(buf, np.uint8).reshape(self.sh, self.sw, 3)
            self.pos += 1
        # now self.last ~ frame want+1, self.prev ~ frame want
        a = f - want
        if self.speed < 0.7 and getattr(self, "prev", None) is not None and 0.02 < a < 0.98:
            return cv2.addWeighted(self.prev, 1 - a, self.last, a, 0)
        return self.prev if getattr(self, "prev", None) is not None and a < 0.5 else self.last

    def content(self, t):
        fr = self._frame_at(t)
        if fr is None:
            return np.zeros((self.H, self.W, 3), np.uint8)
        fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        if self.crop:
            x0, y0, x1, y1 = self.crop
            fr = fr[y0:y1, x0:x1]
        h, w = fr.shape[:2]
        u = fx.ease_io(t / max(self.length, 1e-6))
        z = self.zoom[0] + (self.zoom[1] - self.zoom[0]) * u
        s = max(self.W / w, self.H / h) * z
        M = np.float32([[s, 0, self.W / 2 - w / 2 * s], [0, s, self.H / 2 - h / 2 * s]])
        out = cv2.warpAffine(fr, M, (self.W, self.H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        d = self.s.get("dim", 0)
        if d:  # left-weighted darkening so overlaid text stays legible
            ramp = np.linspace(1 - d * 1.6, 1 - d * 0.4, self.W).clip(0, 1).astype(np.float32)
            out = (out.astype(np.float32) * ramp[None, :, None]).astype(np.uint8)
        return out


def draw_modern_overlay(shot, ov, layer, t, t0, op):
    """CNBC-style overlays usable on any shot. Returns True if handled."""
    k, kind = shot.k, ov["type"]
    lang = shot.lang
    e = ease_out((t - t0) / 0.35)
    if kind == "title":
        # big condensed title that slams in (matches the M1 thumbnail):
        # lines: ["BACK IN", "THE *RED*"], hl: [r,g,b]
        size = ov.get("size", 230) * k
        hl = tuple(ov.get("hl", RED))
        e = ease_out((t - t0) / 0.28)
        if e <= 0:
            return True
        sc = 1.18 - 0.18 * e
        x0, y = [v * k for v in ov.get("pos", [150, 250])]
        for ln in ov["lines"]:
            x = x0
            for part, is_hl in [(p_, i % 2 == 1) for i, p_ in enumerate(re.split(r"\*", L(ln, lang)))]:
                if not part:
                    continue
                spr, w, h = word_sprite(part, "display", size, 400, PAPER)
                if sc != 1:
                    spr = cv2.resize(spr, (max(1, int(spr.shape[1] * sc)), max(1, int(spr.shape[0] * sc))))
                    w, h = w * sc, h * sc
                if is_hl:
                    layer.poly_fill([(x - 14 * k, y + h * 0.04), (x + w + 14 * k, y + h * 0.04),
                                     (x + w + 14 * k, y + h * 0.90), (x - 14 * k, y + h * 0.90)], hl, int(255 * e))
                layer.blit(spr, x, y, e)
                x += w
            y += size * 0.95 * sc
        return True
    if kind == "chain":
        # steps left to right over footage, straight arrows, the current step in amber; soft band behind
        steps = ov["steps"]; n = len(steps)
        y = ov.get("y", 780) * k
        dt = ov.get("dt", 1.6)
        fs = ov.get("size", 54) * k
        band = D.Layer(shot.W, shot.H)
        band.poly_fill([(0, y - 120 * k), (shot.W, y - 120 * k), (shot.W, y + 120 * k), (0, y + 120 * k)], (0, 0, 0), 150)
        band.a = cv2.GaussianBlur(band.a, (0, 0), 40 * k)
        layer.merge(band, e)
        wid = [max(word_sprite(ln, "sans", fs, 800, PAPER)[1] for ln in L(s_, lang).split("\n")) for s_ in steps]
        xs = [150 * k + (shot.W - 300 * k) * (j + 0.5) / n for j in range(n)]
        for j in range(n):
            tj = t0 + shot.T(ov.get("t", 0.3) + dt * j)
            ej = ease_out((t - tj) / 0.35)
            if ej <= 0:
                continue
            cur = tj <= t < t0 + shot.T(ov.get("t", 0.3) + dt * (j + 1)) or (j == n - 1)
            col = AMBER if cur else PAPER
            lines = L(steps[j], lang).split("\n")
            sp = [word_sprite(ln, "sans", fs, 800, col) for ln in lines]
            hh = sum(s_[2] for s_ in sp) + 6 * k * (len(sp) - 1)
            yy = y - hh / 2
            for s_, w_, h_ in sp:
                layer.blit(s_, xs[j] - w_ / 2, yy + (1 - ej) * 14 * k, ej)
                yy += h_ + 6 * k
            if j > 0:
                ea = ease_out((t - tj + 0.1) / 0.4)
                x1 = xs[j - 1] + wid[j - 1] / 2 + 26 * k
                xe = xs[j] - wid[j] / 2 - 26 * k
                x2 = x1 + (xe - x1) * ea
                L_ = 20 * k
                layer.line((x1, y), (x2 - (L_ if ea > 0.98 else 0), y), (200, 205, 215), thick=5)
                if ea > 0.98:
                    layer.poly_fill([(x2, y), (x2 - L_, y - L_ * 0.6), (x2 - L_, y + L_ * 0.6)], (200, 205, 215), 255)
        return True
    if kind == "checklist":
        # numbered list on the left over footage; items before `cur` appear at once, item `cur` animates in amber
        x, y = [v * k for v in ov.get("pos", [110, 250])]
        items, cur = ov["items"], ov.get("cur", len(ov["items"]) - 1)
        scr = D.Layer(shot.W, shot.H)
        scr.poly_fill([(0, 0), (shot.W * 0.52, 0), (shot.W * 0.52, shot.H), (0, shot.H)], (0, 0, 0), 165)
        scr.a = cv2.GaussianBlur(scr.a, (0, 0), 90 * k)
        layer.merge(scr, 1.0)
        lab = L(ov.get("label", ""), lang)
        if lab:
            ls, lw, lh = word_sprite(lab, "sans", 34 * k, 700, HL_TEXT)
            layer.poly_fill([(x - 14 * k, y), (x + lw + 14 * k, y), (x + lw + 14 * k, y + lh + 10 * k), (x - 14 * k, y + lh + 10 * k)], AMBER, 255)
            layer.blit(ls, x - 4, y + 4 * k, 1.0)
            y += lh + 60 * k
        for j, it in enumerate(items[:cur + 1]):
            ej = 1.0 if j < cur else ease_out((t - t0 - shot.T(ov.get("t", 0.3))) / 0.4)
            if ej <= 0:
                continue
            is_cur = j == cur
            ns, nw, nh = word_sprite(f"{j + 1:02d}", "sans", 64 * k, 800, AMBER if is_cur else (150, 156, 168))
            ts_, tw_, th_ = word_sprite(L(it, lang), "sans", 52 * k, 800 if is_cur else 600, PAPER if is_cur else (190, 196, 206))
            dx = (1 - ej) * 30 * k
            layer.blit(ns, x - 4 - dx, y, ej)
            layer.blit(ts_, x + nw + 30 * k - dx, y + (nh - th_) / 2, ej)
            y += max(nh, th_) + 34 * k
        return True
    if kind == "stat":
        # yellow label tag + big white figure(s) sitting on footage
        x, y = [v * k for v in ov.get("pos", [110, 760])]
        lab = L(ov["label"], lang)
        ls, lw, lh = word_sprite(lab, "sans", 34 * k, 700, HL_TEXT)
        pad = 14 * k
        layer.poly_fill([(x - pad, y), (x + lw + pad, y), (x + lw + pad, y + lh + 10 * k), (x - pad, y + lh + 10 * k)], AMBER, int(255 * e))
        layer.blit(ls, x - 4, y + 4 * k, e)
        cx = x
        for i, item in enumerate(ov["values"]):
            ti = t0 + shot.T(item.get("t", 0.4 + 0.9 * i))
            ei = ease_out((t - ti) / 0.35)
            if ei <= 0:
                continue
            small = L(item.get("small", ""), lang)
            col = RED if item.get("neg") else _COLS.get(item.get("color"), PAPER)
            vs, vw, vh = word_sprite(L(item["value"], lang), "sans", ov.get("size", 96) * k, 800, col)
            sw = 0
            if small:
                ss_, sw, sh = word_sprite(small.upper(), "sans", 28 * k, 700, (230, 230, 230))
                layer.blit(ss_, cx - 4, y + lh + 30 * k, ei)
            layer.blit(vs, cx - 4, y + lh + (70 if small else 24) * k + (1 - ei) * 16 * k, ei)
            cx += max(vw, sw) + 90 * k
        return True
    if kind == "lower3":
        x, y = [v * k for v in ov.get("pos", [110, 850])]
        ns, nw, nh = word_sprite(L(ov["name"], lang), "sans", 44 * k, 800, PAPER)
        ts, tw, th = word_sprite(L(ov.get("title", ""), lang), "sans", 26 * k, 500, (225, 225, 225))
        bar_h = nh + th + 14 * k
        layer.poly_fill([(x, y), (x + 8 * k, y), (x + 8 * k, y + bar_h * e), (x, y + bar_h * e)], AMBER, 255)
        # soft scrim for legibility on bright footage
        scr = D.Layer(shot.W, shot.H)
        scr.poly_fill([(x - 40 * k, y - 30 * k), (x + max(nw, tw) + 90 * k, y - 30 * k),
                       (x + max(nw, tw) + 90 * k, y + bar_h + 30 * k), (x - 40 * k, y + bar_h + 30 * k)], (0, 0, 0), 120)
        scr.a = cv2.GaussianBlur(scr.a, (0, 0), 24 * k)
        layer.merge(scr, e)
        layer.blit(ns, x + 26 * k - (1 - e) * 20 * k, y, e)
        layer.blit(ts, x + 28 * k - (1 - e) * 20 * k, y + nh + 8 * k, e)
        return True
    if kind == "loc":
        x, y = 70 * k, 60 * k
        ls, lw, lh = word_sprite(L(ov["text"], lang), "sans", 26 * k, 700, PAPER)
        sw0 = word_sprite(L(ov["sub"], lang), "sans", 22 * k, 500, PAPER)[1] if ov.get("sub") else 0
        # no box: a tight soft shadow shaped like the text keeps it legible on bright sky
        scr = D.Layer(shot.W, shot.H)
        scr.blit(word_sprite(L(ov["text"], lang), "sans", 26 * k, 700, (0, 0, 0))[0], x + 26 * k, y + 2 * k, 1.0)
        if ov.get("sub"):
            scr.blit(word_sprite(L(ov["sub"], lang), "sans", 22 * k, 500, (0, 0, 0))[0], x + 26 * k, y + lh + 10 * k, 1.0)
        scr.a = np.clip(cv2.GaussianBlur(scr.a, (0, 0), 5 * k).astype(np.float32) * 1.6, 0, 200).astype(np.uint8)
        layer.merge(scr, e)
        layer.dot(x + 9 * k, y + lh / 2 + 2 * k, 7 * k, AMBER, dark=AMBER)
        layer.blit(ls, x + 26 * k, y, e)
        if ov.get("sub"):  # second line, e.g. the city under an airport name
            ss_, sw_, sh_ = word_sprite(L(ov["sub"], lang), "sans", 22 * k, 500, (225, 225, 225))
            layer.blit(ss_, x + 26 * k, y + lh + 8 * k, ease_out((t - t0 - 0.15) / 0.35))
        return True
    if kind == "chapters":
        x, y = [v * k for v in ov.get("pos", [110, 330])]
        cur = ov.get("current", 0)
        for i, it in enumerate(ov["items"]):
            ti = t0 + shot.T(0.12 * i)
            ei = ease_out((t - ti) / 0.3)
            if ei <= 0:
                continue
            is_cur = i == cur and t > t0 + shot.T(0.12 * len(ov["items"]) + 0.3)
            size = 46 if is_cur else 40
            spr, w, h = word_sprite(L(it, lang), "sans", size * k, 800 if is_cur else 600, HL_TEXT if is_cur else PAPER)
            if is_cur:
                layer.poly_fill([(x - 14 * k, y - 2 * k), (x + w + 14 * k, y - 2 * k), (x + w + 14 * k, y + h + 6 * k), (x - 14 * k, y + h + 6 * k)], AMBER, 255)
            layer.blit(spr, x - 4 - (1 - ei) * 30 * k, y, ei * (1.0 if is_cur or i == cur else 0.85))
            y += h + 22 * k
        return True
    return False


MODERN["m_clip"] = MClip
MODERN["m_bars"] = MBars


_COLS = {"red": RED, "amber": AMBER, "grey": (112, 124, 146), "white": PAPER, "teal": (41, 184, 154)}


def _head(shot, layer, t, fg):
    """Chart title + subtitle top-left; returns the y below them."""
    k = shot.k
    ts, tw, th = word_sprite(L(shot.s.get("title", ""), shot.lang), "sans", 46 * k, 800, fg)
    layer.blit(ts, 150 * k, 110 * k, ease_out(t / 0.4))
    y = 110 * k + th
    if shot.s.get("subtitle"):
        ss, sw, sh = word_sprite(L(shot.s["subtitle"], shot.lang), "sans", 30 * k, 500, (170, 178, 192))
        layer.blit(ss, 150 * k, y + 10 * k, ease_out(t / 0.4))
        y += sh + 10 * k
    if shot.s.get("note"):
        ns, nw, nh = word_sprite(L(shot.s["note"], shot.lang), "sans", 24 * k, 500, (150, 158, 172))
        layer.blit(ns, 150 * k, shot.H - 70 * k, ease_out(t / 0.4))
    return y


class MStats(MShot):
    """Up to 4 reported figures side by side. Each value appears whole (never counts through).
      title, subtitle, note, items: [{value, label, t, color}]"""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        fg = PAPER if self.bgname != "paper" else INK
        _head(self, layer, t, fg)
        items = self.s["items"]
        n = len(items)
        if self.s.get("grid"):   # 2x2 scorecard, large enough to read on a phone
            cw, rh = (self.W - 300 * k) / 2, 300 * k
            for i, it in enumerate(items):
                t0 = self.T(it.get("t", 0.4 + 1.2 * i))
                e = ease_out((t - t0) / 0.35)
                if e <= 0:
                    continue
                x, y = 150 * k + (i % 2) * cw, 300 * k + (i // 2) * rh
                layer.poly_fill([(x, y), (x + 8 * k, y), (x + 8 * k, y + 230 * k), (x, y + 230 * k)], AMBER, int(255 * e))
                vs, vw, vh = word_sprite(L(it["value"], self.lang), "sans", 110 * k, 800, AMBER)
                layer.blit(vs, x + 40 * k, y + (1 - e) * 16 * k, e)
                for j, ln in enumerate(L(it["label"], self.lang).split("\n")):
                    ls, lw, lh = word_sprite(ln, "sans", 52 * k, 700, fg)
                    layer.blit(ls, x + 40 * k, y + vh + 18 * k + j * 62 * k, ease_out((t - t0 - 0.15) / 0.35))
            super().overlays(layer, t)
            return
        colw = (self.W - 300 * k) / n
        size = self.s.get("size", 150 if n <= 2 else 120 if n == 3 else 96)
        for i, it in enumerate(items):
            t0 = self.T(it.get("t", 0.4 + 1.2 * i))
            e = ease_out((t - t0) / 0.35)
            if e <= 0:
                continue
            x = 150 * k + i * colw
            col = _COLS.get(it.get("color"), AMBER)
            vs, vw, vh = word_sprite(L(it["value"], self.lang), "sans", size * k, 800, col)
            y = self.H / 2 - vh / 2 + self.s.get("y", 20) * k
            layer.blit(vs, x - 4, y + (1 - e) * 18 * k, e)
            for j, ln in enumerate(L(it["label"], self.lang).split("\n")):
                ls, lw, lh = word_sprite(ln, "sans", 36 * k, 600, fg)
                layer.blit(ls, x - 2, y + vh + 24 * k + j * 46 * k, ease_out((t - t0 - 0.15) / 0.35))
        super().overlays(layer, t)


class MVersus(MShot):
    """Two companies, a few rows of comparable figures. Rows build one at a time.
      title, subtitle, note, heads: [left, right], rows: [{label, a, b, t}]"""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        fg = PAPER
        _head(self, layer, t, fg)
        xa, xb = 860 * k, 1390 * k
        y = 330 * k
        e = ease_out((t - self.T(0.2)) / 0.35)
        for x, name, col in ((xa, self.s["heads"][0], PAPER), (xb, self.s["heads"][1], AMBER)):
            hs, hw, hh = word_sprite(L(name, self.lang), "sans", 40 * k, 800, col)
            layer.blit(hs, x - 4, y, e)
        y += 120 * k
        rows = self.s["rows"]
        rh = min(150, 520 / max(1, len(rows))) * k
        for i, r in enumerate(rows):
            t0 = self.T(r.get("t", 0.8 + 1.5 * i))
            e = ease_out((t - t0) / 0.35)
            if e > 0:
                ls, lw, lh = word_sprite(L(r["label"], self.lang), "sans", 36 * k, 600, (190, 198, 212))
                layer.blit(ls, 150 * k, y + 22 * k, e)
                a, aw, ah = word_sprite(L(r["a"], self.lang), "sans", 72 * k, 800, PAPER)
                layer.blit(a, xa - 4, y + (1 - e) * 14 * k, e)
            eb = ease_out((t - t0 - 0.45) / 0.35)
            if eb > 0:
                b, bw, bh = word_sprite(L(r["b"], self.lang), "sans", 72 * k, 800, AMBER)
                layer.blit(b, xb - 4, y + (1 - eb) * 14 * k, eb)
            y += rh
        super().overlays(layer, t)


class MHub(MShot):
    """Abstract hub-and-spoke: a centre node, spokes to named cities (not a map), then one
    highlighted connection (a -> hub -> b). spokes: [names]; path: [a, b]; hub: name."""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        _head(self, layer, t, PAPER)
        cx, cy, R = 960 * k, 600 * k, 330 * k
        names = self.s["spokes"]
        n = len(names)
        pts = {}
        for i, nm in enumerate(names):
            a = -math.pi / 2 + 2 * math.pi * i / n
            pts[nm] = (cx + R * 1.55 * math.cos(a), cy + R * math.sin(a))
        p_a, p_b = self.s.get("path", [None, None])
        hl_t = self.T(self.s.get("path_t", 3.0))
        for i, nm in enumerate(names):
            ti = self.T(0.6 + 0.12 * i)
            e = ease_out((t - ti) / 0.4)
            if e <= 0:
                continue
            x, y = pts[nm]
            on = nm in (p_a, p_b) and t > hl_t
            col = AMBER if on else (96, 108, 130)
            ex, ey = cx + (x - cx) * e, cy + (y - cy) * e
            layer.line((cx, cy), (ex, ey), col, thick=5 if on else 3)
            layer.dot(x, y, 9 * k * e, AMBER if on else (170, 178, 192), dark=INK)
            ns, nw, nh = word_sprite(nm, "sans", 34 * k, 700 if on else 500, PAPER if on else (190, 198, 212))
            dx = 22 * k if x >= cx - 5 else -nw - 22 * k
            layer.blit(ns, x + dx, y - nh / 2, e)
        e = ease_out((t - self.T(0.2)) / 0.4)
        layer.dot(cx, cy, 22 * k * e, AMBER, dark=INK)
        hs, hw, hh = word_sprite(L(self.s["hub"], self.lang), "sans", 44 * k, 800, PAPER)
        bx0, by0 = cx - hw / 2 - 16 * k, cy + 30 * k
        layer.poly_fill([(bx0, by0), (bx0 + hw + 32 * k, by0), (bx0 + hw + 32 * k, by0 + hh + 16 * k), (bx0, by0 + hh + 16 * k)], INK, int(255 * e))
        layer.blit(hs, cx - hw / 2, cy + 38 * k, e)
        super().overlays(layer, t)


class MCycle(MShot):
    """A loop of 3-5 short steps around a circle; each step lights up in turn.
      title, steps: [text], t0, dt"""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        _head(self, layer, t, PAPER)
        steps = self.s["steps"]
        n = len(steps)
        sc = self.s.get("scale", 1.0)
        cx, cy, R = 960 * k, 600 * k, 300 * k * sc
        t0, dt = self.s.get("t0", 0.6), self.s.get("dt", 1.6)
        for i in range(n):
            ti = self.T(t0 + dt * i)
            e = ease_out((t - ti) / 0.4)
            if e <= 0:
                continue
            a0 = -90 + 360 * i / n
            a = math.radians(a0)
            x, y = cx + R * 1.5 * math.cos(a), cy + R * math.sin(a)
            ea = ease_out((t - ti - 0.3) / (dt * 0.7))
            if not self.s.get("loop", True):
                # a chain, not a loop: steps left to right, straight arrows between text edges, no arrow back
                fs = 46 * k * sc
                wid = [max(word_sprite(ln, "sans", fs, 800, PAPER)[1] for ln in L(s_, self.lang).split("\n")) for s_ in steps]
                xs_all = [150 * k + (self.W - 300 * k) * (j + 0.5) / n for j in range(n)]
                xs = xs_all[i]
                x, y = xs, 600 * k
                if i < n - 1 and ea > 0:
                    x1 = xs + wid[i] / 2 + 26 * k
                    xe = xs_all[i + 1] - wid[i + 1] / 2 - 26 * k
                    x2 = x1 + (xe - x1) * ea
                    L_ = 20 * k
                    layer.line((x1, y), (x2 - (L_ if ea > 0.98 else 0), y), (110, 122, 146), thick=5)
                    if ea > 0.98:
                        layer.poly_fill([(x2, y), (x2 - L_, y - L_ * 0.6), (x2 - L_, y + L_ * 0.6)], (110, 122, 146), 255)
                ea = 0
            if ea > 0:
                span = 360 / n
                a1, a2 = a0 + span * 0.22, a0 + span * (0.22 + 0.56 * ea)
                arc = [(cx + R * 1.5 * math.cos(math.radians(u)), cy + R * math.sin(math.radians(u)))
                       for u in np.linspace(a1, a2, 30)]
                for p, q in zip(arc[:-1], arc[1:]):
                    layer.line(p, q, (110, 122, 146), thick=4)
                if ea > 0.98:
                    p, q = arc[-2], arc[-1]
                    ang = math.atan2(q[1] - p[1], q[0] - p[0])
                    L_ = 22 * k
                    layer.poly_fill([q, (q[0] - L_ * math.cos(ang - 0.45), q[1] - L_ * math.sin(ang - 0.45)),
                                     (q[0] - L_ * math.cos(ang + 0.45), q[1] - L_ * math.sin(ang + 0.45))], (110, 122, 146), 255)
            cur = ti <= t < self.T(t0 + dt * (i + 1)) or (i == n - 1 and t >= ti)
            col = AMBER if cur else PAPER
            lines = L(steps[i], self.lang).split("\n")
            fs_ = (46 if not self.s.get("loop", True) else 40) * k * sc
            sp = [word_sprite(ln, "sans", fs_, 800 if cur else 600, col) for ln in lines]
            hh = sum(s_[2] for s_ in sp) + 6 * k * (len(sp) - 1)
            yy = y - hh / 2
            for s_, w_, h_ in sp:
                layer.blit(s_, x - w_ / 2, yy + (1 - e) * 14 * k, e)
                yy += h_ + 6 * k
        super().overlays(layer, t)


class MEnd(MShot):
    """End screen: MJF wordmark + one line, left side; right side left clear for YouTube end-screen elements."""

    def __init__(self, spec, ctx):
        spec = {"bg": "ink", **spec}
        super().__init__(spec, ctx)

    def overlays(self, layer, t):
        k = self.k
        word, w, h = word_sprite("MJF", "sans", 120 * k, 900, PAPER)
        x, y = 150 * k, 330 * k
        e = ease_out(t / 0.35)
        layer.poly_fill([(x + 4 * k, y + h * 0.92), (x + 22 * k, y + h * 0.92),
                         (x + 40 * k, y + h * 0.08), (x + 22 * k, y + h * 0.08)], (255, 205, 64), int(255 * e))
        layer.blit(word, x + 58 * k, y, ease_out((t - 0.15) / 0.4))
        yy = y + h + 50 * k
        for i, ln in enumerate(self.s.get("lines", [])):
            ls, lw, lh = word_sprite(L(ln, self.lang), "sans", (44 if i == 0 else 32) * k, 700 if i == 0 else 500,
                                     PAPER if i == 0 else (170, 178, 192))
            layer.blit(ls, x, yy, ease_out((t - 0.4 - 0.2 * i) / 0.4))
            yy += lh + 18 * k
        super().overlays(layer, t)


MODERN.update({"m_stats": MStats, "m_versus": MVersus, "m_hub": MHub, "m_cycle": MCycle, "m_end": MEnd})


class MInset(MClip):
    """Low-resolution archive interview, framed instead of blown up: the clip sits at a modest
    size on the navy ground (never more than `max_scale` x its source pixels), with name,
    role and source set beside it. name, role, source, max_scale (default 2.2)."""

    def content(self, t):
        fr = self._frame_at(t)
        bg = np.full((self.H, self.W, 3), INK, np.uint8)
        if fr is None:
            return bg
        fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        if self.crop:
            x0, y0, x1, y1 = self.crop
            fr = fr[y0:y1, x0:x1]
        h, w = fr.shape[:2]
        s = min(self.s.get("width", 1180) * self.k / w, self.s.get("max_scale", 2.2) * self.k * 1.5)
        u = fx.ease_io(t / max(self.length, 1e-6))
        s *= 1.0 + 0.025 * u
        nw, nh = int(w * s), int(h * s)
        im = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_CUBIC)
        x, y = int(90 * self.k), int((self.H - nh) / 2)
        bg[y:y + nh, x:x + nw] = im
        self._box = (x, y, nw, nh)
        return bg

    def overlays(self, layer, t):
        k = self.k
        x, y, nw, nh = getattr(self, "_box", (110 * k, 300 * k, 1000 * k, 560 * k))
        tx = x + nw + 56 * k
        e = ease_out((t - 0.2) / 0.4)
        layer.poly_fill([(tx, y + 4 * k), (tx + 8 * k, y + 4 * k), (tx + 8 * k, y + 150 * k), (tx, y + 150 * k)], AMBER, int(255 * e))
        yy = y
        for i, txt in enumerate(L(self.s["name"], self.lang).split(" ", 1) if self.s.get("split_name", True) else [L(self.s["name"], self.lang)]):
            ns, w_, h_ = word_sprite(txt, "sans", 62 * k, 800, PAPER)
            layer.blit(ns, tx + 30 * k, yy, e)
            yy += h_ + 6 * k
        rs, w_, h_ = word_sprite(L(self.s.get("role", ""), self.lang), "sans", 30 * k, 500, (200, 206, 216))
        layer.blit(rs, tx + 32 * k, yy + 14 * k, ease_out((t - 0.35) / 0.4))
        if self.s.get("source"):
            ss_, w_, h_ = word_sprite(L(self.s["source"], self.lang).upper(), "sans", 20 * k, 700, (150, 158, 172))
            layer.blit(ss_, x, y + nh + 20 * k, ease_out((t - 0.35) / 0.4))
        super(MClip, self).overlays(layer, t)


MODERN["m_inset"] = MInset
_COLS["teal"] = (41, 184, 154)
MODERN["m_waterfall"] = MWaterfall
