"""ATLAS NOIR "Newsroom" direction: modern, sophisticated, data-led.
Reference register: NYT video/graphics and CNBC Make It, without copying either brand.

    python3 tools/styleframes_newsroom.py  -> build/styleframes/N_*.png + newsroom.jpg

Rules:
- Flat backgrounds (ink #111214 / paper #F5F3EE). No textures, vignettes, grain, or sepia.
- Type: Newsreader (editorial serif) for headlines/quotes; Libre Franklin for labels, numbers, UI.
- One accent: amber #F0A12E (dark mode) / #C9781C (light mode). Neutral greys for everything else.
- Maps: flat vector, light-grey land, white sea, thin borders; focus countries filled; precise labels.
- Data is a visual: big numerals, dot grids, timelines.
- Archive images full-bleed, natural colour, understated captions.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import shapefile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kp.geo import Proj  # noqa: E402

FD = ROOT / "assets" / "src" / "fonts"
NE = ROOT / "assets" / "src" / "ne" / "shp"
W, H = 1280, 720
OUT = ROOT / "build" / "styleframes"
INK, PAPER = (17, 18, 20), (245, 243, 238)
AMBER, AMBER_L = (240, 161, 46), (201, 120, 28)
G1, G2, G3 = (110, 110, 112), (160, 158, 154), (222, 219, 212)


def font(kind, size, wght=400, opsz=None):
    path = {"serif": "newsreader_Newsreader.ttf", "sans": "librefranklin_LibreFranklin.ttf"}[kind]
    f = ImageFont.truetype(str(FD / path), size)
    try:
        vals = []
        for a in f.get_variation_axes():
            n = a["name"] if isinstance(a["name"], str) else a["name"].decode()
            n = n.lower()
            if n.startswith("weight"):
                vals.append(wght)
            elif n.startswith("optical"):
                vals.append(opsz or min(max(size, a["minimum"]), a["maximum"]))
            else:
                vals.append(a["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f


def caps(d, xy, text, size, fill, wght=600, track=0.12):
    f = font("sans", size, wght)
    x, y = xy
    for c in text:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + track * size
    return x


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * s + .5), int(img.height * s + .5)), Image.LANCZOS)
    return img.crop(((img.width - w) // 2, (img.height - h) // 2, (img.width - w) // 2 + w, (img.height - h) // 2 + h))


# ------------------------------------------------------------------ title (dark)
def N_title():
    img = Image.new("RGB", (W, H), INK)
    photo = cover(Image.open(ROOT / "assets/pd/ep01/kumasi_burning_prior.png").convert("RGB"), 760, H)
    a = np.asarray(photo, np.float32)
    ramp = np.clip((np.arange(760) / 760) * 1.6, 0, 1)[None, :, None]  # fade into ink on the left
    a = a * 0.62 * ramp + np.array(INK, np.float32) * (1 - ramp)
    img.paste(Image.fromarray(a.astype(np.uint8)), (W - 760, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([80, 236, 86, 470], fill=AMBER)
    caps(d, (110, 236), "ATLAS NOIR  ·  EPISODE 1", 15, AMBER, 700, 0.18)
    f = font("serif", 84, 500, 72)
    d.text((106, 270), "Stolen from", font=f, fill=PAPER)
    d.text((106, 360), "Africa", font=f, fill=PAPER)
    d.text((110, 476), "Seven treasures Europe took, and the fight to get them back.",
           font=font("sans", 20, 400), fill=G2)
    d.text((W - 360, H - 40), "The burning of Kumasi, 1874 · Illustrated London News", font=font("sans", 12, 400), fill=G1)
    return img


# ----------------------------------------------------------------- object (light)
def N_object():
    img = Image.new("RGB", (W, H), PAPER).convert("RGBA")
    disk = Image.open(ROOT / "assets/pd/ep01/asante_souldisk_2_cut.png").convert("RGBA")
    disk.thumbnail((470, 470))
    x, y = 900 - disk.width // 2, 360 - disk.height // 2
    sh = Image.new("RGBA", disk.size, (0, 0, 0, 0))
    sh.putalpha(disk.split()[3].point(lambda v: v * 70 // 255))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (x + 10, y + 22))
    img.alpha_composite(disk, (x, y))
    d = ImageDraw.Draw(img)
    caps(d, (100, 188), "KUMASI, GHANA", 15, AMBER_L, 700, 0.16)
    f = font("sans", 58, 800)
    d.text((96, 216), "Ghana is", font=f, fill=INK)
    d.text((96, 282), "borrowing", font=f, fill=INK)
    d.text((96, 348), "its own gold.", font=f, fill=INK)
    w = f.getlength("its own gold.")
    d.rectangle([98, 418, 98 + w, 424], fill=AMBER)
    # data chips
    for i, (big, small) in enumerate((("32", "objects on loan"), ("2030", "loan ends"))):
        cx = 100 + i * 200
        d.text((cx, 452), big, font=font("sans", 44, 700), fill=INK)
        d.text((cx + 2, 506), small.upper(), font=font("sans", 12, 600), fill=G1)
    d.line([(296, 458), (296, 522)], fill=G3, width=2)
    d.text((100, H - 46), "Asante soul disk, 19th century. Cleveland Museum of Art (CC0). Not one of the 32 loaned objects.",
           font=font("sans", 12, 400), fill=G1)
    return img.convert("RGB")


# -------------------------------------------------------------------- map (light)
def countries(proj, bbox, size):
    r = shapefile.Reader(str(NE / "ne_10m_admin_0_countries"))
    names = [f[0] for f in r.fields[1:]]
    sx, sy = size[0] / proj.width, size[1] / proj.height
    out = []
    for sr in r.iterShapeRecords():
        b = sr.shape.bbox
        if b[2] < bbox[0] or b[0] > bbox[2] or b[3] < bbox[1] or b[1] > bbox[3]:
            continue
        rec = dict(zip(names, sr.record))
        pts = np.asarray(sr.shape.points)
        idx = list(sr.shape.parts) + [len(pts)]
        polys = []
        for i in range(len(idx) - 1):
            p = pts[idx[i]:idx[i + 1]]
            x, y = proj(p[:, 0], p[:, 1])
            polys.append(np.stack([x * sx, y * sy], 1))
        out.append((rec["ISO_A3"], rec["ADMIN"], polys))
    return out


def N_map():
    bbox = (-48, 0, 52, 60)
    proj = Proj(bbox, 10)
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    focus = {"GHA": AMBER_L, "GBR": INK}
    cs = countries(proj, bbox, (W, H))
    for iso, _n, polys in cs:
        for p in polys:
            d.polygon([tuple(q) for q in p], fill=focus.get(iso, G3))
    for iso, _n, polys in cs:
        for p in polys:
            if len(p) > 2:
                d.line([tuple(q) for q in p] + [tuple(p[0])], fill=(255, 255, 255), width=1)

    def pt(lon, lat):
        x, y = proj(lon, lat)
        return float(x) * W / proj.width, float(y) * H / proj.height
    k, l = pt(-1.62, 6.69), pt(-0.13, 51.5)
    t = np.linspace(0, 1, 120)[:, None]
    c = np.array([(k[0] + l[0]) / 2 - 170, (k[1] + l[1]) / 2])
    a = (1 - t) ** 2 * np.array(k) + 2 * (1 - t) * t * c + t ** 2 * np.array(l)
    d.line([tuple(p) for p in a], fill=INK, width=3)
    for p, name, sub, side in ((k, "Kumasi", "where the gold was taken, 1874", 1), (l, "London", "British Museum · V&A", 1)):
        d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=PAPER, outline=INK, width=3)
        d.line([(p[0] + 10, p[1]), (p[0] + 40, p[1])], fill=INK, width=1)
        d.text((p[0] + 46, p[1] - 22), name, font=font("sans", 22, 700), fill=INK)
        d.text((p[0] + 46, p[1] + 4), sub, font=font("sans", 14, 400), fill=G1)
    # legend
    d.rectangle([60, 600, 76, 616], fill=AMBER_L)
    d.text((86, 598), "Ghana", font=font("sans", 15, 500), fill=INK)
    d.rectangle([170, 600, 186, 616], fill=INK)
    d.text((196, 598), "United Kingdom", font=font("sans", 15, 500), fill=INK)
    d.text((60, 40), "Where the gold went", font=font("serif", 34, 500, 36), fill=INK)
    d.text((60, H - 36), "Map: Natural Earth (public domain)", font=font("sans", 12, 400), fill=G1)
    return img


# ------------------------------------------------------------------- data (dark)
def N_data():
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    caps(d, (80, 90), "CÔTE D'IVOIRE'S REQUEST TO FRANCE", 15, AMBER, 700, 0.16)
    d.text((76, 118), "1", font=font("sans", 150, 800), fill=AMBER)
    d.text((176, 182), "of 148", font=font("sans", 64, 300), fill=PAPER)
    d.text((80, 300), "objects has come home:\nthe Djidji Ayôkwé talking drum.", font=font("serif", 30, 400, 30), fill=G2, spacing=10)
    # dot grid 148
    cols, r, gap = 14, 11, 30
    x0, y0 = 700, 120
    for i in range(148):
        cx, cy = x0 + (i % cols) * gap, y0 + (i // cols) * gap
        if i == 0:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=AMBER)
        else:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(70, 70, 74), width=2)
    ly = y0 + 11 * gap + 12
    d.ellipse([x0 - 6, ly - 6, x0 + 6, ly + 6], fill=AMBER)
    d.text((x0 + 14, ly - 9), "returned (March 2026)", font=font("sans", 14, 400), fill=G1)
    d.ellipse([x0 + 214, ly - 6, x0 + 226, ly + 6], outline=(110, 110, 114), width=2)
    d.text((x0 + 234, ly - 9), "still requested", font=font("sans", 14, 400), fill=G1)
    d.text((80, H - 46), "Source: Africanews, 13 March 2026; Archaeology, 19 March 2026", font=font("sans", 12, 400), fill=G1)
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fns = (N_title, N_object, N_map, N_data)
    sheet = Image.new("RGB", (2 * 960 + 30, 2 * 540 + 30), (40, 40, 40))
    for i, fn in enumerate(fns):
        im = fn()
        im.save(OUT / f"{fn.__name__}.png")
        sheet.paste(im.resize((960, 540), Image.LANCZOS), (10 + (i % 2) * 970, 10 + (i // 2) * 550))
    sheet.save(OUT / "newsroom.jpg", quality=90)
    print(OUT / "newsroom.jpg")


if __name__ == "__main__":
    main()
