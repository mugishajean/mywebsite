"""ATLAS NOIR brand components: logo sting, countdown rank card, verdict stamp.

The Africa outline is the real coastline from Natural Earth (public domain),
extracted once and cached, so the logo is accurate rather than hand-drawn.
"""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import draw as D
from . import fx
from .config import CACHE, PAL
from .geo import Proj, land_mask

BRAND = {
    "name": "ATLAS NOIR",
    "tagline": {"en": "Africa's history, with receipts", "fr": "L'Afrique, cartes sur table"},
    "gold": (214, 176, 92),
    "bone": (238, 228, 206),
    "ink": (14, 13, 12),
}

VERDICT = {
    "home": {"en": "Home", "fr": "Rentré", "color": (104, 196, 128)},
    "partly": {"en": "Partly home", "fr": "En partie rentré", "color": (236, 186, 70)},
    "loan": {"en": "On loan", "fr": "En prêt", "color": (240, 150, 70)},
    "europe": {"en": "Still in Europe", "fr": "Toujours en Europe", "color": (232, 86, 66)},
}


@lru_cache(maxsize=1)
def africa_mask():
    africa_outline()
    return cv2.imread(str(CACHE / "africa_mask.png"), cv2.IMREAD_GRAYSCALE)


@lru_cache(maxsize=1)
def africa_outline():
    """Africa's coastline as a closed polygon in normalised coords (0..1, y down)."""
    f = CACHE / "africa_outline.npy"
    if f.exists() and (CACHE / "africa_mask.png").exists():
        return np.load(f)
    bbox = (-19.0, -36.0, 52.5, 38.5)
    proj = Proj(bbox, 12)
    m = land_mask(proj, bbox)
    # Cut the Suez isthmus so Sinai/Asia separate from Africa.
    x0, _ = proj(32.45, 0)
    _, y0 = proj(0, 29.6)
    m[: int(y0), int(x0):] = 0
    _, lbl, _, _ = cv2.connectedComponentsWithStats((m > 127).astype(np.uint8), 8)
    cx, cy = proj(20, 5)
    keep = (lbl == lbl[int(cy), int(cx)]).astype(np.uint8)
    cs, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(c)
    solid = np.zeros_like(keep)
    cv2.drawContours(solid, [c], -1, 255, -1)  # solid fill: lakes must not show as holes
    cv2.imwrite(str(CACHE / "africa_mask.png"), solid[y:y + h, x:x + w])
    c = cv2.approxPolyDP(c, 1.2, True)[:, 0, :].astype(np.float32)
    c[:, 0] /= proj.width
    c[:, 1] /= proj.height
    np.save(f, c)
    return c


def _poly_len(p):
    d = np.diff(np.vstack([p, p[:1]]), axis=0)
    return np.hypot(d[:, 0], d[:, 1])


def _partial(p, frac):
    """First `frac` of a closed polyline (by length)."""
    seg = _poly_len(p)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1] * min(max(frac, 0), 1)
    pts = np.vstack([p, p[:1]])
    i = np.searchsorted(cum, L) - 1
    i = min(max(i, 0), len(seg) - 1)
    u = (L - cum[i]) / max(seg[i], 1e-9)
    return np.vstack([pts[: i + 1], pts[i] + (pts[i + 1] - pts[i]) * u])


@lru_cache(maxsize=8)
def wordmark_sprite(text, size, color, tracking=0.18):
    f = D.font("display", size)
    widths = [f.getbbox(ch)[2] - f.getbbox(ch)[0] if ch != " " else size * 0.35 for ch in text]
    gap = size * tracking
    W = int(sum(widths) + gap * (len(text) - 1) + 20)
    asc, desc = f.getmetrics()
    img = Image.new("RGBA", (W, asc + desc + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 10
    for ch, w in zip(text, widths):
        if ch != " ":
            b = f.getbbox(ch)
            d.text((x - b[0], 10), ch, font=f, fill=D.rgba(color))
        x += w + gap
    return D.sprite_from_pil(img, radius=max(6, size // 14), alpha=180)


@lru_cache(maxsize=16)
def verdict_sprite(label, color, scale=1.35, angle=-4.0):
    """Rubber-stamp style verdict: double border, small caps, slight tilt."""
    f = D.font("smallcaps", int(58 * scale))
    b = f.getbbox(label.upper())
    tw, th = b[2] - b[0], b[3] - b[1]
    px, py = int(34 * scale), int(20 * scale)
    w, h = tw + 2 * px, th + 2 * py
    img = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = D.rgba(color, 235)
    d.rectangle([10, 10, 10 + w, 10 + h], fill=D.rgba((16, 14, 12), 205), outline=c, width=max(3, int(5 * scale)))
    d.rectangle([10 + 8 * scale, 10 + 8 * scale, 10 + w - 8 * scale, 10 + h - 8 * scale], outline=c, width=max(1, int(2 * scale)))
    d.text((10 + px - b[0], 10 + py - b[1]), label.upper(), font=f, fill=c)
    img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
    return D.sprite_from_pil(img, radius=int(8 * scale), alpha=170)


def draw_emblem(layer, k, cx, cy, r, t, t0=0.0):
    """Compass ring + Africa outline drawing itself in gold."""
    gold = BRAND["gold"]
    # Africa outline, traced over 1.5 s
    poly = africa_outline()
    pw = poly[:, 0].max() - poly[:, 0].min()
    ph = poly[:, 1].max() - poly[:, 1].min()
    s = (r * 1.25) / max(pw, ph)
    P = np.stack([(poly[:, 0] - poly[:, 0].min() - pw / 2) * s + cx,
                  (poly[:, 1] - poly[:, 1].min() - ph / 2) * s + cy], 1)
    frac = fx.smooth((t - t0) / 1.5)
    if frac > 0:
        part = _partial(P, frac)
        q = (part * 16).astype(np.int32)
        cv2.polylines(layer.a, [q], False, D.rgba(gold, 70), max(6, int(9 * k)), cv2.LINE_AA, 4)
        cv2.polylines(layer.a, [q], False, D.rgba(gold), max(2, int(3 * k)), cv2.LINE_AA, 4)
        if frac >= 1:
            fill = fx.smooth((t - t0 - 1.5) / 0.6)
            if fill > 0:
                # Fill from the raster land mask (the simplified outline can self-intersect).
                m = africa_mask()
                fw, fh = max(1, int(pw * s)), max(1, int(ph * s))
                a = cv2.resize(m, (fw, fh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 * (0.24 * fill)
                X0, Y0 = int(round(cx - fw / 2)), int(round(cy - fh / 2))
                reg = layer.a[Y0:Y0 + fh, X0:X0 + fw].astype(np.float32)
                a = a[:reg.shape[0], :reg.shape[1], None]
                col = np.array([*gold, 255], np.float32)
                layer.a[Y0:Y0 + fh, X0:X0 + fw] = np.clip(col * a + reg * (1 - a), 0, 255).astype(np.uint8)
        layer.used = True
    # Compass ring, drawn as an arc from north, clockwise
    rp = fx.smooth((t - t0 - 0.5) / 1.1)
    if rp > 0:
        ang = 360 * rp
        for rr, th, a in ((r, max(2, int(3 * k)), 255), (r + 14 * k, max(1, int(1.5 * k)), 160)):
            cv2.ellipse(layer.a, (int(cx * 16), int(cy * 16)), (int(rr * 16), int(rr * 16)), -90, 0, ang,
                        D.rgba(gold, a), th, cv2.LINE_AA, 4)
        for i in range(36):
            a_deg = i * 10
            if a_deg > ang:
                break
            L = (18 if i % 9 == 0 else 8) * k
            a_rad = math.radians(a_deg - 90)
            p0 = (cx + math.cos(a_rad) * (r - L), cy + math.sin(a_rad) * (r - L))
            p1 = (cx + math.cos(a_rad) * r, cy + math.sin(a_rad) * r)
            layer.line(p0, p1, gold, max(1, int(2 * k)))
        layer.used = True
    # North point
    npnt = fx.smooth((t - t0 - 1.4) / 0.4)
    if npnt > 0:
        tip = (cx, cy - r - 40 * k * npnt)
        layer.poly_fill([tip, (cx - 12 * k, cy - r + 4 * k), (cx + 12 * k, cy - r + 4 * k)], gold, 255)
