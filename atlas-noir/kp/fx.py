"""Frame-level effects: easing, grade, vignette frame, grain, transitions."""
import math
from functools import lru_cache

import cv2
import numpy as np

from .config import GRADE


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_io(x):
    """Gentle cubic ease-in-out, for camera moves."""
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ramp(t, t0, dur):
    """0 before t0, smooth 0->1 over dur seconds."""
    if dur <= 0:
        return 1.0 if t >= t0 else 0.0
    return smooth((t - t0) / dur)


@lru_cache(maxsize=4)
def vignette_mask(w, h, strength=1.0):
    """Soft black projector frame: rounded inner rectangle with a blurred edge.

    Measured on the reference: the dark border is about 3% of the width, and
    the inner edge is blurred over roughly the same distance.
    """
    s = w / 1920.0
    m = np.zeros((h, w), np.float32)
    ix, iy, r = int(46 * s), int(38 * s), int(60 * s)
    cv2.rectangle(m, (ix + r, iy), (w - ix - r, h - iy), 1.0, -1)
    cv2.rectangle(m, (ix, iy + r), (w - ix, h - iy - r), 1.0, -1)
    for cx, cy in [(ix + r, iy + r), (w - ix - r, iy + r), (ix + r, h - iy - r), (w - ix - r, h - iy - r)]:
        cv2.circle(m, (cx, cy), r, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 26 * s)
    # Gentle radial falloff toward the corners on top of the frame.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    radial = 1 - 0.22 * np.clip(d - 0.55, 0, 1) ** 1.5
    m = m * radial
    m = 1 - strength * (1 - m)
    return m[..., None].astype(np.float32)


@lru_cache(maxsize=2)
def grain_tiles(w, h, n=8, seed=3):
    rng = np.random.default_rng(seed)
    tiles = []
    for _ in range(n):
        # Generated at 1/3 resolution: softer, more film-like grain that also
        # compresses far better than per-pixel noise.
        g = rng.normal(0, 1, (h // 3, w // 3)).astype(np.float32)
        g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
        tiles.append(g)
    return tiles


def grade(img_u8, params=None):
    """Desaturate + split-tone (blue-grey shadows, sepia highlights) + mild S-curve."""
    p = dict(GRADE)
    if params:
        p.update(params)
    x = img_u8.astype(np.float32) * (1 / 255.0)
    lum = x[..., 0:1] * 0.299 + x[..., 1:2] * 0.587 + x[..., 2:3] * 0.114
    x = lum + (x - lum) * p["sat"]
    shadow = np.array([0.88, 0.96, 1.08], np.float32)
    high = np.array([1.06, 1.00, 0.88], np.float32)
    tint = shadow + (high - shadow) * lum
    x = x * (1 + p["tone"] * (tint - 1))  # multiplicative split-tone keeps the chroma left by desat
    c = p["contrast"]
    if c:
        s = x * x * (3 - 2 * np.clip(x, 0, 1))
        x = x * (1 - c) + s * c
    x = p["lift"] + x * (1 - p["lift"])
    return x  # float32 0..1


def finish(x_float, frame_idx, vignette=True):
    h, w = x_float.shape[:2]
    if vignette:
        x_float = x_float * vignette_mask(w, h)
    return np.clip(x_float * 255 + 0.5, 0, 255).astype(np.uint8)


def add_grain(frame_u8, frame_idx, amount=None):
    """Film grain, applied once at assembly (not in cached clips).

    The pattern changes every 2nd frame and is luma-only: enough to unify mixed
    sources, without the per-frame white noise that tripled the bitrate.
    """
    if amount is None:
        amount = GRADE["grain"]
    if not amount:
        return frame_u8
    h, w = frame_u8.shape[:2]
    g = grain_tiles(w, h)[(frame_idx // 2) % 8]
    out = frame_u8.astype(np.float32) + (g * (amount * 255))[..., None]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def composite(base_u8, over_premul):
    """Composite a premultiplied RGBA uint8 overlay onto an RGB uint8 frame."""
    if over_premul is None:
        return base_u8
    a = over_premul[..., 3:4].astype(np.float32) * (1 / 255.0)
    out = over_premul[..., :3].astype(np.float32) + base_u8.astype(np.float32) * (1 - a)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- transitions
def leak_layer(w, h, p):
    """Warm gold light leak sweeping left to right; p in 0..1, peak at 0.5."""
    sw, sh = w // 8, h // 8
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    cx = (-0.3 + 1.6 * p) * sw
    cy = 0.35 * sh
    d = np.sqrt(((xx - cx) / (0.32 * sw)) ** 2 + ((yy - cy) / (0.75 * sh)) ** 2)
    blob = np.exp(-d ** 2 * 2.2)
    streak = np.exp(-(((xx - cx * 0.92) / (0.05 * sw)) ** 2)) * 0.35
    # Peak about 0.55: a warm sweep, not a white-out (v1 at 1.0 blew the frame out).
    inten = 0.55 * math.sin(math.pi * p) ** 1.5
    L = (blob + streak) * inten
    L = cv2.resize(L.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    color = np.array([1.0, 0.72, 0.36], np.float32)
    return L[..., None] * color


@lru_cache(maxsize=2)
def _flare_maps(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w * 0.5) / (w * 0.5)) ** 2 + ((yy - h * 0.46) / (h * 0.5)) ** 2)
    streak = np.exp(-((yy - h * 0.46) / (h * 0.035)) ** 2) * np.exp(-((xx - w * 0.5) / (w * 0.6)) ** 2)
    return d, streak


def _flare(a_u8, b_u8, p, strong=True):
    """White-gold burn: the outgoing frame blows out from a hot centre with an
    anamorphic streak; the incoming frame emerges from the glare.
    strong=False is a quick exposure pop for cuts inside a sequence."""
    h, w = a_u8.shape[:2]
    d, streak = _flare_maps(w, h)
    src = a_u8 if p < 0.5 else b_u8
    x = src.astype(np.float32) / 255
    e = math.sin(math.pi * p) ** (1.1 if strong else 2.0)
    radius = 0.15 + 1.6 * e
    bloom = np.clip(1 - d / radius, 0, 1) ** 1.5
    M = np.clip(bloom * 1.2 + streak * (0.9 if strong else 0.4) + e * (0.78 if strong else 0.35), 0, 1) * e
    warm = np.array([1.0, 0.9, 0.72], np.float32)
    x = 1 - (1 - x) * (1 - M[..., None] * warm)
    return np.clip(x * 255 + 0.5, 0, 255).astype(np.uint8)


def transition(a_u8, b_u8, p, kind):
    """Blend outgoing frame a into incoming frame b; p 0..1."""
    if kind == "cut":
        return b_u8
    q = smooth(p)
    if kind == "black":
        if q < 0.5:
            return (a_u8.astype(np.float32) * (1 - 2 * q)).astype(np.uint8)
        return (b_u8.astype(np.float32) * (2 * q - 1)).astype(np.uint8)
    if kind == "slide":
        # Push: outgoing slides left, incoming enters from the right.
        h, w = a_u8.shape[:2]
        off = int(round(w * smooth(p)))
        out = np.empty_like(a_u8)
        out[:, : w - off] = a_u8[:, off:]
        out[:, w - off:] = b_u8[:, : off]
        return out
    if kind in ("flare", "flash"):
        return _flare(a_u8, b_u8, p, strong=(kind == "flare"))
    out = a_u8.astype(np.float32) * (1 - q) + b_u8.astype(np.float32) * q
    if kind == "leak":
        L = leak_layer(out.shape[1], out.shape[0], p)
        o = out / 255.0
        o = 1 - (1 - o) * (1 - np.clip(L, 0, 1))  # screen blend
        out = o * 255
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
