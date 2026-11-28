"""Relief-map base builder from Natural Earth data (no GDAL/shapely needed).

Projection: plate carree with an x-scale of cos(mid-latitude), which is close
enough to conformal for the small regions and low latitudes used here.
"""
import hashlib
import json
import math

import cv2
import numpy as np
import shapefile
from PIL import Image

from .config import CACHE, NE_DIR, PAL, PAPER

Image.MAX_IMAGE_PIXELS = None


class Proj:
    """Maps lon/lat to base-image pixels for a bbox (west, south, east, north)."""

    def __init__(self, bbox, ppd):
        self.w0, self.s0, self.e0, self.n0 = bbox
        self.ppd = ppd
        self.k = math.cos(math.radians((self.s0 + self.n0) / 2))
        self.width = int(round((self.e0 - self.w0) * ppd * self.k))
        self.height = int(round((self.n0 - self.s0) * ppd))

    def __call__(self, lon, lat):
        lon = np.asarray(lon, dtype=np.float64)
        lat = np.asarray(lat, dtype=np.float64)
        return (lon - self.w0) * self.ppd * self.k, (self.n0 - lat) * self.ppd

    def deg_to_px(self, deg):
        """Horizontal degrees of longitude to pixels."""
        return deg * self.ppd * self.k


_SR = None


def _shaded_relief():
    global _SR
    if _SR is None:
        _SR = np.asarray(Image.open(NE_DIR / "sr" / "SR_50M.tif"), dtype=np.float32)
    return _SR


def _ring_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def _shape_parts(shape):
    pts = np.asarray(shape.points, dtype=np.float64)
    idx = list(shape.parts) + [len(pts)]
    return [pts[idx[i]:idx[i + 1]] for i in range(len(idx) - 1)]


def _bbox_hit(b, bbox, pad=1.0):
    return not (b[2] < bbox[0] - pad or b[0] > bbox[2] + pad or b[3] < bbox[1] - pad or b[1] > bbox[3] + pad)


def _to_cv(proj, part, shift=4):
    x, y = proj(part[:, 0], part[:, 1])
    return np.round(np.stack([x, y], 1) * (1 << shift)).astype(np.int32)


def land_mask(proj, bbox):
    """Anti-aliased land mask (uint8). Outer rings fill, holes cut (lon/lat CW = outer)."""
    m = np.zeros((proj.height, proj.width), np.uint8)
    r = shapefile.Reader(str(NE_DIR / "shp" / "ne_10m_land"))
    outers, holes = [], []
    for s in r.iterShapes():
        if not _bbox_hit(s.bbox, bbox):
            continue
        for part in _shape_parts(s):
            # Shapefile rings: clockwise = outer. In lon/lat axes, CW has negative signed area.
            (outers if _ring_area(part) < 0 else holes).append(_to_cv(proj, part))
    if outers:
        cv2.fillPoly(m, outers, 255, cv2.LINE_AA, 4)
    if holes:
        cv2.fillPoly(m, holes, 0, cv2.LINE_AA, 4)
    return m


def polylines(proj, bbox, layer, max_scalerank=None):
    r = shapefile.Reader(str(NE_DIR / "shp" / layer))
    names = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        if not _bbox_hit(sr.shape.bbox, bbox):
            continue
        rec = dict(zip(names, sr.record))
        rank = rec.get("scalerank", 0) or 0
        if max_scalerank is not None and rank > max_scalerank:
            continue
        for part in _shape_parts(sr.shape):
            out.append((rank, rec.get("name", ""), _to_cv(proj, part)))
    return out


def _paper_texture(h, w):
    p = np.asarray(Image.open(PAPER).convert("L"), dtype=np.float32)
    # Crop away the gutter/binding at the left edge of the scan.
    p = p[60:-60, 140:-60]
    p = cv2.resize(p, (max(w, 1), max(h, 1)), interpolation=cv2.INTER_CUBIC)
    p = cv2.GaussianBlur(p, (0, 0), 1.2)
    return p / max(np.median(p), 1.0)


def build_relief(bbox, ppd, river_rank=6, sea_grad_deg=2.5, relief_gain=1.0):
    """Return (RGB uint8 image, Proj). Cached on disk by parameters."""
    key = hashlib.sha1(json.dumps([list(bbox), ppd, river_rank, sea_grad_deg, relief_gain, "relief-v4"]).encode()).hexdigest()[:12]
    path = CACHE / f"relief_{key}.png"
    proj = Proj(bbox, ppd)
    if path.exists():
        return np.asarray(Image.open(path).convert("RGB")), proj

    H, W = proj.height, proj.width
    # --- shaded relief, resampled from the 2-arcminute global raster
    sr = _shaded_relief()
    xs = np.arange(W, dtype=np.float32)
    ys = np.arange(H, dtype=np.float32)
    lon = proj.w0 + xs / (ppd * proj.k)
    lat = proj.n0 - ys / ppd
    col = (lon - (-179.98333333)) / (1 / 30)
    row = (89.98333333 - lat) / (1 / 30)
    mapx = np.broadcast_to(col[None, :], (H, W)).astype(np.float32)
    mapy = np.broadcast_to(row[:, None], (H, W)).astype(np.float32)
    hs = cv2.remap(sr, mapx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    flat = np.percentile(hs, 60)
    # relief_gain > 1 exaggerates the hillshade (useful at continental scale,
    # where the Sahara/Sahel otherwise read as a flat beige field).
    shade = np.clip((hs / max(flat, 1.0)) ** relief_gain, 0.40, 1.45)

    land = land_mask(proj, bbox).astype(np.float32) / 255.0

    # --- sea: steel-blue gradient by distance from the *mainland* coast.
    # Small islands are removed first (morphological opening), otherwise every
    # islet gets a large bright halo. Islands keep a thin halo of their own below.
    k = max(3, int(ppd * 0.9) | 1)
    mainland = cv2.morphologyEx((land > 0.5).astype(np.uint8), cv2.MORPH_OPEN,
                                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    dist = cv2.distanceTransform((mainland == 0).astype(np.uint8), cv2.DIST_L2, 5) / ppd  # degrees
    depth = np.clip(dist / sea_grad_deg, 0, 1) ** 0.7
    sea = (np.array(PAL["sea_shallow"], np.float32)[None, None] * (1 - depth[..., None])
           + np.array(PAL["sea_deep"], np.float32)[None, None] * depth[..., None])
    # Faint bathymetric banding, like engraved coastal hatching.
    band = 0.5 + 0.5 * np.cos(dist * 2 * math.pi / 0.35)
    sea *= (1 - 0.035 * band * (1 - depth))[..., None]

    # --- land: warm sand modulated by relief; very low-frequency tint drift
    rng = np.random.default_rng(7)
    noise = cv2.resize(rng.random((8, 8)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    tint = np.array(PAL["land"], np.float32)[None, None] * (0.94 + 0.10 * noise[..., None])
    landrgb = tint * shade[..., None]

    img = sea * (1 - land[..., None]) + landrgb * land[..., None]

    # Light halo on the sea side of the coast.
    halo = cv2.GaussianBlur(land, (0, 0), max(ppd / 40, 1.5)) * (1 - land)
    img += (halo * 40)[..., None]

    # --- rivers and coastline
    over = img.copy()
    lw = max(1, int(round(ppd / 120)))
    for rank, _name, pts in polylines(proj, bbox, "ne_10m_rivers_lake_centerlines"):
        if rank > river_rank:
            continue
        w = max(1, int(round(lw * (1.6 if rank <= 2 else 1.0))))
        cv2.polylines(over, [pts], False, PAL["river"], w, cv2.LINE_AA, 4)
    for _rank, _name, pts in polylines(proj, bbox, "ne_10m_coastline"):
        cv2.polylines(over, [pts], False, PAL["coast"], max(1, lw), cv2.LINE_AA, 4)
    img = over

    # --- paper grain from the blank verso of the 1591 sheet
    img *= (0.72 + 0.28 * _paper_texture(H, W))[..., None]

    out = np.clip(img, 0, 255).astype(np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(path)
    return out, proj
