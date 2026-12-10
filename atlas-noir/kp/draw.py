"""Overlay drawing in screen space.

The overlay is a premultiplied-alpha RGBA uint8 array. OpenCV's anti-aliased
drawing onto a zeroed 4-channel array produces premultiplied output directly
(colour * coverage, alpha * coverage), and drawing over existing content is a
correct premultiplied "over", so lines, rings and arrowheads all stay
anti-aliased. Text is rendered with Pillow into cached sprites.
"""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONT_WEIGHTS, FONTS, PAL

SHIFT = 4
F = 1 << SHIFT


def font(name, size):
    return _font(name, int(round(size)))


@lru_cache(maxsize=128)
def _font(name, size):
    f = ImageFont.truetype(str(FONTS[name]), size)
    if name in FONT_WEIGHTS:
        try:
            f.set_variation_by_axes([FONT_WEIGHTS[name]])
        except Exception:
            pass
    return f


def rgba(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), int(a))


def premul(img_rgba):
    a = np.asarray(img_rgba, dtype=np.float32)
    a[..., :3] *= a[..., 3:4] / 255.0
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


class Layer:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.a = np.zeros((h, w, 4), np.uint8)
        self.used = False

    # ---------------------------------------------------------------- blits
    def blit(self, spr, x, y, opacity=1.0):
        """Paste a premultiplied sprite with top-left at (x, y)."""
        if opacity <= 0.002:
            return
        h, w = spr.shape[:2]
        x, y = int(round(x)), int(round(y))
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, self.w), min(y + h, self.h)
        if x0 >= x1 or y0 >= y1:
            return
        s = spr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
        if opacity < 0.999:
            s *= opacity
        d = self.a[y0:y1, x0:x1].astype(np.float32)
        out = s + d * (1 - s[..., 3:4] / 255.0)
        self.a[y0:y1, x0:x1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)
        self.used = True

    def merge(self, other, opacity=1.0):
        if not other.used or opacity <= 0.002:
            return
        s = other.a.astype(np.float32) * opacity
        d = self.a.astype(np.float32)
        self.a = np.clip(s + d * (1 - s[..., 3:4] / 255.0) + 0.5, 0, 255).astype(np.uint8)
        self.used = True

    # ------------------------------------------------------------ primitives
    def ring(self, x, y, r, col, thick=3, dark=PAL["ring_dark"]):
        if r <= 0.5:
            return
        c = (int(x * F), int(y * F))
        cv2.circle(self.a, c, int(r * F), rgba(dark, 200), thick + 3, cv2.LINE_AA, SHIFT)
        cv2.circle(self.a, c, int(r * F), rgba(col), thick, cv2.LINE_AA, SHIFT)
        self.used = True

    def dot(self, x, y, r, col, dark=PAL["ring_dark"]):
        c = (int(x * F), int(y * F))
        cv2.circle(self.a, c, int((r + 2.5) * F), rgba(dark, 230), -1, cv2.LINE_AA, SHIFT)
        cv2.circle(self.a, c, int(r * F), rgba(col), -1, cv2.LINE_AA, SHIFT)
        self.used = True

    def line(self, p0, p1, col, thick=2, alpha=255):
        cv2.line(self.a, (int(p0[0] * F), int(p0[1] * F)), (int(p1[0] * F), int(p1[1] * F)),
                 rgba(col, alpha), thick, cv2.LINE_AA, SHIFT)
        self.used = True

    def poly_fill(self, pts, col, alpha):
        p = (np.asarray(pts, np.float64) * F).astype(np.int32)
        cv2.fillPoly(self.a, [p], rgba(col, alpha), cv2.LINE_AA, SHIFT)
        self.used = True

    def route(self, pts, frac, col=PAL["route"], dark=PAL["route_dark"], thick=5,
              dash=26, gap=16, arrow=True):
        """Dashed polyline revealed up to `frac` of its length, with an arrowhead."""
        pts = np.asarray(pts, np.float64)
        if len(pts) < 2 or frac <= 0:
            return
        seg = np.diff(pts, axis=0)
        L = np.hypot(seg[:, 0], seg[:, 1])
        cum = np.concatenate([[0], np.cumsum(L)])
        total = cum[-1] * min(frac, 1.0)

        def at(s):
            i = min(np.searchsorted(cum, s, side="right") - 1, len(L) - 1)
            u = (s - cum[i]) / max(L[i], 1e-9)
            return pts[i] + seg[i] * u, seg[i] / max(L[i], 1e-9)

        pieces = []
        s = 0.0
        while s < total:
            e = min(s + dash, total)
            n = max(2, int((e - s) / 6) + 1)
            pieces.append(np.array([at(v)[0] for v in np.linspace(s, e, n)]))
            s = e + gap
        for p in pieces:
            q = (p * F).astype(np.int32)
            cv2.polylines(self.a, [q], False, rgba(dark, 190), thick + 4, cv2.LINE_AA, SHIFT)
        for p in pieces:
            q = (p * F).astype(np.int32)
            cv2.polylines(self.a, [q], False, rgba(col), thick, cv2.LINE_AA, SHIFT)
        if arrow and total > 30:
            tip, d = at(total)
            n = np.array([-d[1], d[0]])
            size = thick * 4.2
            tri = np.array([tip + d * size * 0.6, tip - d * size + n * size * 0.75, tip - d * size - n * size * 0.75])
            big = tri + (tri - tri.mean(0)) * 0.25
            self.poly_fill(big, dark, 200)
            self.poly_fill(tri, col, 255)
        self.used = True


# ------------------------------------------------------------------ sprites
def _shadowed(img, radius=7, offset=(0, 4), alpha=150):
    """Add a soft drop shadow under an RGBA sprite."""
    pad = radius * 3
    W, H = img.width + pad * 2, img.height + pad * 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = img.split()[3].point(lambda v: v * alpha // 255)
    blk = Image.new("RGBA", img.size, (0, 0, 0, 255))
    blk.putalpha(a)
    sh.paste(blk, (pad + offset[0], pad + offset[1]), blk)
    sh = sh.filter(ImageFilter.GaussianBlur(radius))
    sh.alpha_composite(img, (pad, pad))
    return sh, pad


def _text_size(f, text):
    b = f.getbbox(text)
    return b[2] - b[0], b[3] - b[1], b


@lru_cache(maxsize=256)
def tag_sprite(text, sub=None, scale=1.0):
    """Yellow map tag (dark serif caps) with optional dark date sub-tag below.

    Returns (premultiplied array, anchor_x, anchor_y) where the anchor is the
    bottom-centre of the tag, to sit just above the pin dot.
    """
    f = font("smallcaps", 34 * scale)
    tw, th, b = _text_size(f, text.upper())
    px, py = int(16 * scale), int(9 * scale)
    w, h = tw + 2 * px, int(th + 2 * py)
    sub_img = None
    if sub:
        fs = font("serif", 24 * scale)
        sw, sh_, sb = _text_size(fs, sub)
        sub_img = Image.new("RGBA", (sw + int(18 * scale), sh_ + int(12 * scale)), rgba(PAL["subtag_bg"], 235))
        ImageDraw.Draw(sub_img).text((int(9 * scale) - sb[0], int(6 * scale) - sb[1]), sub, font=fs,
                                     fill=rgba(PAL["subtag_text"]))
    H = h + (sub_img.height if sub_img else 0)
    W = max(w, sub_img.width if sub_img else 0)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tag = Image.new("RGBA", (w, h), rgba(PAL["tag_yellow"]))
    d = ImageDraw.Draw(tag)
    d.rectangle([0, 0, w - 1, h - 1], outline=rgba((120, 96, 30)), width=max(1, int(1.5 * scale)))
    d.text((px - b[0], py - b[1]), text.upper(), font=f, fill=rgba(PAL["tag_text"]))
    img.alpha_composite(tag, ((W - w) // 2, 0))
    if sub_img:
        img.alpha_composite(sub_img, ((W - w) // 2, h))
    out, pad = _shadowed(img, radius=int(6 * scale), alpha=140)
    return premul(out), pad + W / 2, pad + H


@lru_cache(maxsize=256)
def plaque_sprite(title, sub=None, scale=1.0, color=None):
    """Brick-red label plaque: small-caps title over a small-caps subtitle."""
    col = color or PAL["plaque_red"]
    ft = font("smallcaps", 40 * scale)
    tw, th, tb = _text_size(ft, title)
    sw = sh_ = 0
    if sub:
        fs = font("smallcaps_semi", 25 * scale)
        sw, sh_, sb = _text_size(fs, sub)
    px, py, gap = int(22 * scale), int(12 * scale), int(7 * scale)
    w = max(tw, sw) + 2 * px
    h = th + (gap + sh_ if sub else 0) + 2 * py
    img = Image.new("RGBA", (w, h), rgba(col, 242))
    d = ImageDraw.Draw(img)
    d.rectangle([3, 3, w - 4, h - 4], outline=rgba(PAL["plaque_sub"], 110), width=1)
    d.text((px - tb[0], py - tb[1]), title, font=ft, fill=rgba(PAL["plaque_text"]))
    if sub:
        d.text((px - sb[0], py + th + gap - sb[1]), sub, font=fs, fill=rgba(PAL["plaque_sub"]))
    out, pad = _shadowed(img, radius=int(8 * scale), alpha=160)
    return premul(out), pad, w, h


@lru_cache(maxsize=64)
def chip_sprite(text, scale=1.0):
    """Top-left date chip: dark plaque, thin gold rules, serif numerals."""
    f = font("serif", 46 * scale)
    tw, th, b = _text_size(f, text)
    px, py = int(26 * scale), int(14 * scale)
    w, h = tw + 2 * px, th + 2 * py
    img = Image.new("RGBA", (w, h), rgba(PAL["chip_bg"], 225))
    d = ImageDraw.Draw(img)
    d.line([(8, 5), (w - 9, 5)], fill=rgba(PAL["chip_rule"]), width=2)
    d.line([(8, h - 6), (w - 9, h - 6)], fill=rgba(PAL["chip_rule"]), width=2)
    d.text((px - b[0], py - b[1]), text, font=f, fill=rgba(PAL["chip_text"]))
    out, pad = _shadowed(img, radius=8, alpha=150)
    return premul(out), pad


@lru_cache(maxsize=64)
def caption_sprite(text, scale=1.0, ink="light"):
    """Italic lettering. ink='light' (cream + dark shadow) for captions and sea
    labels; ink='dark' (brown, faint light halo) for labels on light land."""
    f = font("serif_italic", 25 * scale)
    tw, th, b = _text_size(f, text)
    img = Image.new("RGBA", (tw + 24, th + 14), (0, 0, 0, 0))
    col = rgba(PAL["cream"], 235) if ink == "light" else rgba((52, 40, 28), 240)
    ImageDraw.Draw(img).text((12 - b[0], 7 - b[1]), text, font=f, fill=col)
    if ink == "light":
        out, pad = _shadowed(img, radius=5, offset=(0, 2), alpha=220)
    else:
        halo = img.split()[3].filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
        base = Image.new("RGBA", img.size, rgba((236, 224, 196), 255))
        base.putalpha(halo.point(lambda v: v * 150 // 255))
        base.alpha_composite(img)
        out, pad = base, 0
    return premul(out), pad


def text_block(lines, w_max=None, align="left"):
    """Render a list of (text, fontname, size, colour, gap_after) into one sprite.

    Lines wider than w_max are word-wrapped.
    """
    rendered = []
    for text, fname, size, col, gap in lines:
        f = font(fname, size)
        words = text.split(" ")
        cur = ""
        wrapped = []
        for wd in words:
            t = (cur + " " + wd).strip()
            if w_max and _text_size(f, t)[0] > w_max and cur:
                wrapped.append(cur)
                cur = wd
            else:
                cur = t
        wrapped.append(cur)
        for i, wl in enumerate(wrapped):
            rendered.append((wl, f, col, gap if i == len(wrapped) - 1 else int(size * 0.28)))
    asc = [f.getmetrics() for _t, f, _c, _g in rendered]
    W = max(_text_size(f, t)[0] for t, f, _c, _g in rendered) + 8
    H = sum(a + d for a, d in asc) + sum(g for *_x, g in rendered) + 8
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 4
    for (t, f, col, gap), (a, ds) in zip(rendered, asc):
        x = 4 if align == "left" else 4 + (W - 8 - _text_size(f, t)[0]) / 2
        d.text((x, y), t, font=f, fill=rgba(col))
        y += a + ds + gap
    return img


@lru_cache(maxsize=64)
def figure_sprite(path, height, flip=False, fade_bottom=0.18, _k100=100):
    """Graded cut-out figure (RGBA PNG) with a soft fade at its base and a
    drop shadow. Returns (premul array, pad, width, height) of the figure."""
    from .config import ROOT
    from .fx import grade
    im = Image.open(ROOT / path).convert("RGBA")
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    w = max(1, int(im.width * height / im.height))
    im = im.resize((w, height), Image.LANCZOS)
    a = np.asarray(im, np.float32)
    rgb = grade(a[..., :3].astype(np.uint8)) * 255
    alpha = a[..., 3]
    if fade_bottom > 0:
        n = int(height * fade_bottom)
        ramp = np.ones(height, np.float32)
        ramp[height - n:] = np.linspace(1, 0, n) ** 1.4
        alpha = alpha * ramp[:, None]
    out = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")
    out, pad = _shadowed(out, radius=max(6, height // 60), offset=(0, 6), alpha=150)
    return premul(out), pad, w, height


@lru_cache(maxsize=64)
def brush_sprite(text, size, style="red"):
    """Big brush-lettered word: brick red with a dark edge, or cream."""
    f = font("brush", size)
    tw, th, b = _text_size(f, text)
    sw = max(2, size // 28)
    img = Image.new("RGBA", (tw + 4 * sw + 20, th + 4 * sw + 20), (0, 0, 0, 0))
    fill = (172, 44, 32, 255) if style == "red" else rgba(PAL["cream"])
    stroke = (32, 14, 10, 235) if style == "red" else (30, 24, 20, 220)
    ImageDraw.Draw(img).text((10 + 2 * sw - b[0], 10 + 2 * sw - b[1]), text, font=f, fill=fill,
                             stroke_width=sw, stroke_fill=stroke)
    out, pad = _shadowed(img, radius=max(6, size // 18), offset=(0, size // 30), alpha=170)
    return premul(out), pad


def sprite_from_pil(img, shadow=True, radius=8, alpha=170):
    if shadow:
        img, pad = _shadowed(img, radius=radius, alpha=alpha)
    else:
        pad = 0
    return premul(img), pad


def circle_mask(w, h, feather):
    m = np.zeros((h, w), np.float32)
    cv2.ellipse(m, (w // 2, h // 2), (w // 2 - feather, h // 2 - feather), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), feather / 2 + 0.1)


def deg_angle(p0, p1):
    return math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
