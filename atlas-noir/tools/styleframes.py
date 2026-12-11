"""Design-direction style frames for ATLAS NOIR (still mock-ups, 1280x720).

    python3 tools/styleframes.py   -> build/styleframes/{A,B,C}_{title,object,map}.png + contact sheet

Three directions, deliberately unlike the Questions d'Histoire look (no
vignette frame, no sepia parchment, no brick-red plaques, no brush script):
  A  Museum Noir      : cinematic black, museum-lit objects, editorial serif, gold hairlines, dark map
  B  Field Notes      : paper collage, taped photos, heavy grotesk, marker highlights, flat paper map
  C  Pan-African Modern: bold colour blocks, duotone images, geometric bands, flat graphic map
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kp.geo import Proj, land_mask, polylines  # noqa: E402

FD = ROOT / "assets" / "src" / "fonts"
W, H = 1280, 720
OUT = ROOT / "build" / "styleframes"
DISK = ROOT / "assets/pd/ep01/asante_souldisk_2_cut.png"
ENGR = ROOT / "assets/pd/ep01/kumasi_burning_prior.png"
PLAQ = ROOT / "assets/pd/ep01/benin_plaque_warrior_cut.png"
KUMASI, LONDON = (-1.62, 6.69), (-0.13, 51.5)


def F(name, size, wght=None, extra=None):
    f = ImageFont.truetype(str(FD / name), size)
    if wght is not None:
        try:
            axes = f.get_variation_axes()
            vals = []
            for a in axes:
                n = a["name"] if isinstance(a["name"], str) else a["name"].decode()
                if n.lower().startswith("weight"):
                    vals.append(wght)
                elif extra and n.lower()[:4] in extra:
                    vals.append(extra[n.lower()[:4]])
                else:
                    vals.append(a["default"])
            f.set_variation_by_axes(vals)
        except Exception:
            pass
    return f


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * s + .5), int(img.height * s + .5)), Image.LANCZOS)
    return img.crop(((img.width - w) // 2, (img.height - h) // 2, (img.width - w) // 2 + w, (img.height - h) // 2 + h))


def tracked(d, xy, text, font, fill, track=0.0, anchor_center=False):
    """Draw text with letter-spacing (track = fraction of font size)."""
    size = font.size
    widths = [font.getlength(c) for c in text]
    total = sum(widths) + track * size * (len(text) - 1)
    x, y = xy
    if anchor_center:
        x -= total / 2
    for c, w in zip(text, widths):
        d.text((x, y), c, font=font, fill=fill)
        x += w + track * size
    return total


# ------------------------------------------------------------------ maps
def map_layers(bbox=(-55, 3, 50, 55), size=(W, H)):
    proj = Proj(bbox, 12)
    m = land_mask(proj, bbox)
    m = cv2.resize(m, size, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    sx, sy = size[0] / proj.width, size[1] / proj.height
    coast = [(p.astype(np.float32) / 16) * np.array([sx, sy], np.float32)
             for _r, _n, p in polylines(proj, bbox, "ne_10m_coastline")]

    def pt(lon, lat):
        x, y = proj(lon, lat)
        return float(x) * sx, float(y) * sy
    return m, coast, pt


def arc(p0, p1, bend=0.22, n=80):
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    cx, cy = mx - dy * bend, my + dx * bend
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * np.array([x0, y0]) + 2 * (1 - t) * t * np.array([cx, cy]) + t ** 2 * np.array([x1, y1])


# ============================================================ A  MUSEUM NOIR
A = {"bg": (8, 8, 9), "bone": (236, 230, 216), "gold": (205, 168, 92), "grey": (150, 146, 138)}


def letterbox(img, ratio=2.39):
    h = int(W / ratio)
    bar = (H - h) // 2
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, bar], fill=(0, 0, 0))
    d.rectangle([0, H - bar, W, H], fill=(0, 0, 0))
    return bar


def A_title():
    img = Image.new("RGB", (W, H), A["bg"])
    eng = cover(Image.open(ENGR).convert("L"), W, H)
    a = np.asarray(eng, np.float32) / 255 * 0.22
    img = Image.fromarray(np.clip(np.dstack([a, a, a * 0.96]) * 255, 0, 255).astype(np.uint8))
    bar = letterbox(img)
    d = ImageDraw.Draw(img)
    tracked(d, (W / 2, 250), "ATLAS NOIR  ·  EPISODE 1", F("inter_Inter.ttf", 18, 500), A["gold"], 0.35, True)
    d.line([(W / 2 - 60, 290), (W / 2 + 60, 290)], fill=A["gold"], width=1)
    f = F("fraunces_Fraunces.ttf", 104, 300, {"opsz": 144})
    tracked(d, (W / 2, 318), "Stolen from Africa", f, A["bone"], 0.0, True)
    tracked(d, (W / 2, 460), "Seven treasures Europe took, and the fight to get them back",
            F("fraunces_Fraunces.ttf", 26, 300, {"opsz": 24}), A["grey"], 0.0, True)
    return img


def A_object():
    img = Image.new("RGB", (W, H), A["bg"])
    # soft museum spotlight
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    spot = np.exp(-(((xx - 880) / 420) ** 2 + ((yy - 360) / 300) ** 2)) * 38
    base = np.dstack([spot + 8, spot + 8, spot + 9])
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    disk = Image.open(DISK).convert("RGBA")
    disk.thumbnail((440, 440))
    img.paste(disk, (930 - disk.width // 2, 360 - disk.height // 2), disk)
    bar = letterbox(img)
    d = ImageDraw.Draw(img)
    x = 92
    tracked(d, (x, 196), "KUMASI  ·  NOVEMBER 2026", F("inter_Inter.ttf", 16, 500), A["gold"], 0.3)
    fb = F("fraunces_Fraunces.ttf", 58, 300, {"opsz": 144})
    fi = F("fraunces_Fraunces.ttf", 58, 300, {"opsz": 144})
    d.text((x, 232), "Ghana is borrowing", font=fb, fill=A["bone"])
    d.text((x, 308), "its own", font=fb, fill=A["bone"])
    d.text((x + fb.getlength("its own "), 308), "gold.", font=fi, fill=A["gold"])
    # museum label
    d.line([(x, 452), (x + 300, 452)], fill=(70, 66, 60), width=1)
    d.text((x, 464), "Soul disk (akrafokonmu)", font=F("fraunces_Fraunces.ttf", 18, 400), fill=A["bone"])
    d.text((x, 490), "Asante, 19th century · gold", font=F("inter_Inter.ttf", 14, 400), fill=A["grey"])
    d.text((x, 510), "Cleveland Museum of Art · CC0", font=F("inter_Inter.ttf", 14, 400), fill=A["grey"])
    return img


def A_map():
    bh = int(W / 2.39)
    # Map fills only the letterbox band, with an aspect matching it (lat 0..60).
    m, coast, pt = map_layers((-50, 0, 50, 60), (W, bh))
    sea = np.array([10, 12, 15], np.float32)
    land = np.array([24, 25, 27], np.float32)
    band_img = Image.fromarray((sea * (1 - m[..., None]) + land * m[..., None]).astype(np.uint8))
    img = Image.new("RGB", (W, H), (0, 0, 0))
    off = (H - bh) // 2
    img.paste(band_img, (0, off))
    coast = [c + np.array([0, off], np.float32) for c in coast]
    _pt = pt
    pt = lambda lon, lat: (_pt(lon, lat)[0], _pt(lon, lat)[1] + off)
    d = ImageDraw.Draw(img)
    for c in coast:
        if len(c) > 1:
            d.line([tuple(p) for p in c], fill=(120, 100, 62), width=1)
    k, l = pt(*KUMASI), pt(*LONDON)
    a = arc(k, l, -0.25)
    d.line([tuple(p) for p in a], fill=A["gold"], width=2)
    for p, lab, sub in ((k, "KUMASI", "Ghana"), (l, "LONDON", "British Museum · V&A")):
        for r, al in ((18, 40), (11, 80)):
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], outline=(*A["gold"],), width=1)
        d.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=A["gold"])
        d.line([(p[0] + 8, p[1]), (p[0] + 60, p[1])], fill=A["gold"], width=1)
        tracked(d, (p[0] + 68, p[1] - 12), lab, F("inter_Inter.ttf", 17, 600), A["bone"], 0.25)
        d.text((p[0] + 68, p[1] + 10), sub, font=F("inter_Inter.ttf", 14, 400), fill=A["grey"])
    letterbox(img)
    return img


# ============================================================ B  FIELD NOTES
B = {"paper": (237, 231, 218), "ink": (22, 20, 18), "hi": (247, 205, 70), "red": (205, 52, 38), "sea": (176, 196, 204)}


def paper():
    rng = np.random.default_rng(3)
    n = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    n = cv2.resize(cv2.GaussianBlur(n, (0, 0), 1.2), (W, H))
    base = np.array(B["paper"], np.float32)[None, None] * (1 + 0.035 * n[..., None])
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")


def taped_photo(canvas, img, box, angle):
    x, y, w, h = box
    ph = cover(img.convert("RGB"), w, h)
    framed = Image.new("RGBA", (w + 24, h + 24), (250, 248, 243, 255))
    framed.paste(ph, (12, 12))
    sh = Image.new("RGBA", framed.size, (0, 0, 0, 110)).filter(ImageFilter.GaussianBlur(2))
    framed = framed.rotate(angle, expand=True, resample=Image.BICUBIC)
    sh = sh.rotate(angle, expand=True).filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(sh, (x + 8, y + 12))
    canvas.alpha_composite(framed, (x, y))
    tape = Image.new("RGBA", (120, 34), (240, 228, 180, 170)).rotate(angle - 8, expand=True)
    canvas.alpha_composite(tape, (x + framed.width // 2 - 60, y - 10))


def marker(d, box):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 - 8, y0 + 8, x1 + 8, y1 + 6], radius=6, fill=B["hi"])


def B_title():
    c = paper()
    taped_photo(c, Image.open(ENGR), (690, 150, 480, 330), -4)
    d = ImageDraw.Draw(c)
    f = F("archivoblack_ArchivoBlack-Regular.ttf", 96)
    d.text((70, 170), "STOLEN", font=f, fill=B["ink"])
    marker(d, (70, 290, 70 + f.getlength("AFRICA"), 380))
    d.text((70, 280), "FROM", font=F("archivoblack_ArchivoBlack-Regular.ttf", 50), fill=B["ink"])
    d.text((70, 330), "AFRICA", font=f, fill=B["ink"])
    d.text((74, 470), "EP. 1  —  7 treasures Europe took,\nand the fight to get them back",
           font=F("spacegrotesk_SpaceGrotesk.ttf", 22, 500), fill=B["ink"])
    d.text((74, 640), "ATLAS NOIR", font=F("spacegrotesk_SpaceGrotesk.ttf", 20, 700), fill=B["red"])
    return c.convert("RGB")


def B_object():
    c = paper()
    disk = Image.open(DISK).convert("RGBA")
    disk.thumbnail((430, 430))
    sh = Image.new("RGBA", disk.size, (0, 0, 0, 0))
    sh.putalpha(disk.split()[3].point(lambda v: v * 90 // 255))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)), (770, 170))
    c.alpha_composite(disk, (755, 150))
    d = ImageDraw.Draw(c)
    # hand-drawn style circle
    pts = [(970 + 250 * math.cos(t) * (1 + 0.03 * math.sin(5 * t)), 365 + 245 * math.sin(t)) for t in np.linspace(0.2, 2 * math.pi + 0.5, 90)]
    d.line(pts, fill=B["red"], width=5)
    f = F("archivoblack_ArchivoBlack-Regular.ttf", 64)
    d.text((70, 210), "GHANA IS", font=f, fill=B["ink"])
    d.text((70, 290), "BORROWING", font=f, fill=B["ink"])
    marker(d, (70, 380, 70 + f.getlength("ITS OWN GOLD"), 445))
    d.text((70, 370), "ITS OWN GOLD", font=f, fill=B["ink"])
    d.text((74, 490), "32 pieces, on loan from London until 2030.", font=F("spacegrotesk_SpaceGrotesk.ttf", 24, 500), fill=B["ink"])
    d.text((74, 640), "Asante soul disk, 19th c. · Cleveland Museum of Art (CC0)", font=F("spacegrotesk_SpaceGrotesk.ttf", 16, 400), fill=(90, 84, 76))
    return c.convert("RGB")


def B_map():
    m, coast, pt = map_layers()
    pap = np.asarray(paper().convert("RGB"), np.float32)
    sea = np.array(B["sea"], np.float32)
    img = sea * (1 - m[..., None]) + pap * m[..., None]
    img = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(img)
    for cst in coast:
        if len(cst) > 1:
            d.line([tuple(p) for p in cst], fill=(60, 56, 50), width=2)
    k, l = pt(*KUMASI), pt(*LONDON)
    a = arc(k, l, -0.25)
    for i in range(0, len(a) - 2, 4):
        d.line([tuple(a[i]), tuple(a[i + 2])], fill=B["red"], width=4)
    for p, lab in ((k, "KUMASI"), (l, "LONDON")):
        d.ellipse([p[0] - 9, p[1] - 9, p[0] + 9, p[1] + 9], fill=B["red"], outline=B["ink"], width=2)
        f = F("archivoblack_ArchivoBlack-Regular.ttf", 28)
        tw = f.getlength(lab)
        d.rectangle([p[0] + 16, p[1] - 20, p[0] + 32 + tw, p[1] + 18], fill=B["ink"])
        d.text((p[0] + 24, p[1] - 18), lab, font=f, fill=B["paper"])
    return img


# ===================================================== C  PAN-AFRICAN MODERN
C = {"indigo": (27, 31, 75), "ochre": (217, 147, 43), "terra": (181, 69, 46), "mal": (31, 122, 90), "bone": (244, 236, 220)}


def duotone(img, dark, light):
    g = np.asarray(img.convert("L"), np.float32) / 255
    g = np.clip((g - 0.08) / 0.84, 0, 1)[..., None]
    out = np.array(dark, np.float32) * (1 - g) + np.array(light, np.float32) * g
    return Image.fromarray(out.astype(np.uint8))


def band(d, y, h, cols):
    """Geometric stripe band: alternating triangles (generic geometry, no specific symbol)."""
    s = h
    for i, x in enumerate(range(0, W + s, s)):
        col = cols[i % len(cols)]
        d.polygon([(x, y + h), (x + s / 2, y), (x + s, y + h)], fill=col)


def C_title():
    img = Image.new("RGB", (W, H), C["indigo"])
    right = duotone(cover(Image.open(ENGR), W // 2, H), C["indigo"], C["ochre"])
    img.paste(right, (W // 2, 0))
    d = ImageDraw.Draw(img)
    band(d, H - 36, 36, [C["ochre"], C["terra"], C["mal"], C["bone"]])
    d.text((70, 150), "EPISODE 1", font=F("spacegrotesk_SpaceGrotesk.ttf", 22, 700), fill=C["ochre"])
    f = F("spacegrotesk_SpaceGrotesk.ttf", 96, 700)
    d.text((66, 190), "STOLEN", font=f, fill=C["bone"])
    d.text((66, 290), "FROM", font=f, fill=C["bone"])
    d.text((66, 390), "AFRICA", font=f, fill=C["ochre"])
    d.text((70, 530), "7 treasures Europe took —\nand the fight to get them back", font=F("spacegrotesk_SpaceGrotesk.ttf", 24, 400), fill=C["bone"], spacing=8)
    return img


def C_object():
    img = Image.new("RGB", (W, H), C["terra"])
    d = ImageDraw.Draw(img)
    d.rectangle([W * 0.55, 0, W, H], fill=C["indigo"])
    disk = Image.open(DISK).convert("RGBA")
    disk.thumbnail((450, 450))
    img.paste(disk, (int(W * 0.775) - disk.width // 2, 360 - disk.height // 2), disk)
    band(d, 0, 30, [C["ochre"], C["bone"], C["mal"], C["indigo"]])
    f = F("spacegrotesk_SpaceGrotesk.ttf", 70, 700)
    d.text((70, 190), "GHANA IS", font=f, fill=C["bone"])
    d.text((70, 270), "BORROWING", font=f, fill=C["bone"])
    d.text((70, 350), "ITS OWN GOLD", font=f, fill=C["ochre"])
    d.rectangle([72, 460, 260, 466], fill=C["bone"])
    d.text((72, 486), "32 pieces · on loan until 2030", font=F("spacegrotesk_SpaceGrotesk.ttf", 26, 500), fill=C["bone"])
    d.text((72, 640), "Asante soul disk, 19th c. · Cleveland Museum of Art (CC0)", font=F("spacegrotesk_SpaceGrotesk.ttf", 16, 400), fill=(240, 210, 190))
    return img


def C_map():
    m, coast, pt = map_layers()
    img = np.array(C["indigo"], np.float32) * (1 - m[..., None]) + np.array(C["ochre"], np.float32) * m[..., None]
    img = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(img)
    k, l = pt(*KUMASI), pt(*LONDON)
    a = arc(k, l, -0.25)
    d.line([tuple(p) for p in a], fill=C["bone"], width=5)
    for p, lab in ((k, "KUMASI"), (l, "LONDON")):
        d.ellipse([p[0] - 12, p[1] - 12, p[0] + 12, p[1] + 12], fill=C["terra"], outline=C["bone"], width=4)
        f = F("spacegrotesk_SpaceGrotesk.ttf", 30, 700)
        tw = f.getlength(lab)
        d.rectangle([p[0] + 20, p[1] - 22, p[0] + 40 + tw, p[1] + 22], fill=C["indigo"])
        d.text((p[0] + 30, p[1] - 20), lab, font=f, fill=C["bone"])
    band(d, H - 30, 30, [C["terra"], C["bone"], C["mal"], C["indigo"]])
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    frames = {"A": (A_title, A_object, A_map), "B": (B_title, B_object, B_map), "C": (C_title, C_object, C_map)}
    sheet = Image.new("RGB", (3 * 640 + 40, 3 * 360 + 40 + 3 * 44), (30, 30, 30))
    names = {"A": "A · Museum Noir", "B": "B · Field Notes", "C": "C · Pan-African Modern"}
    lf = F("inter_Inter.ttf", 26, 600)
    for r, (k, fns) in enumerate(frames.items()):
        ImageDraw.Draw(sheet).text((12, r * (360 + 44) + 8), names[k], font=lf, fill=(235, 235, 235))
        for c, fn in enumerate(fns):
            im = fn()
            im.save(OUT / f"{k}_{fn.__name__.split('_')[1]}.png")
            sheet.paste(im.resize((640, 360), Image.LANCZOS), (c * 660 + 10, r * (360 + 44) + 44))
    sheet.save(OUT / "directions.jpg", quality=90)
    print(OUT / "directions.jpg")


if __name__ == "__main__":
    main()
