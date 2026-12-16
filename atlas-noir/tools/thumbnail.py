"""ATLAS NOIR thumbnails, modern look (1280x720, YouTube's recommended size).

    python3 tools/thumbnail.py episodes/ep01_stolen/thumbs.yaml

Design rules (match the video's look so the click and the content feel like one brand):
- One hero: a real object or archive image, large. Never AI faces.
- 2-4 words, Libre Franklin Black. One phrase on an amber highlight block (*phrase*).
- Solid ink / paper / amber backgrounds, or a darkened archive photo.
- Optional big number (data thumbnails: "1 of 148").
- Small brand mark (Africa icon + ATLAS NOIR) bottom-left for recognition.
- Must read at phone size: every variant is also saved at 320x180 for checking.

Spec:
  variants:
    - id: A
      bg: ink                       # ink | paper | amber | path/to/image.jpg
      hero: assets/pd/ep01/x_cut.png
      lines: ["*ON LOAN*", "Ghana's own gold"]
      number: null                  # e.g. "1/148"
      accent: [255, 197, 37]        # optional highlight colour (default amber)
      dim: 0.25                     # optional: left-to-right darkening instead of flat 0.36
      focus: 0.5                    # optional: horizontal crop position of a photo bg (0 left .. 1 right)
      brand: false                  # optional: hide the ATLAS NOIR mark
"""
import re
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kp.brand import africa_mask  # noqa: E402

FD = ROOT / "assets" / "src" / "fonts"
W, H = 1280, 720
INK, PAPER, AMBER = (17, 18, 20), (245, 243, 238), (240, 161, 46)
AMBER_DEFAULT = AMBER


def ff(size, wght=900):
    f = ImageFont.truetype(str(FD / "librefranklin_LibreFranklin.ttf"), size)
    try:
        f.set_variation_by_axes([wght])
    except Exception:
        pass
    return f


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * s + .5), int(img.height * s + .5)), Image.LANCZOS)
    return img.crop(((img.width - w) // 2, (img.height - h) // 2, (img.width - w) // 2 + w, (img.height - h) // 2 + h))


def background(bg, dim=None, focus=0.5):
    if bg in ("ink", "paper", "amber"):
        return Image.new("RGBA", (W, H), {"ink": INK, "paper": PAPER, "amber": AMBER}[bg] + (255,)), bg
    img = Image.open(ROOT / bg).convert("RGB")
    s = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * s + .5), int(img.height * s + .5)), Image.LANCZOS)
    x0 = int((img.width - W) * focus)
    img = img.crop((x0, (img.height - H) // 2, x0 + W, (img.height - H) // 2 + H))
    if dim is None:
        a = np.asarray(img, np.float32) * 0.36
    else:  # keep the photo bright on the right, darken behind the text on the left
        ramp = np.linspace(dim, 1.0, W, dtype=np.float32).clip(0, 1) ** 1.4
        a = np.asarray(img, np.float32) * ramp[None, :, None]
    return Image.fromarray(a.astype(np.uint8)).convert("RGBA"), "ink"


def hero(canvas, path, tone):
    im = Image.open(ROOT / path).convert("RGBA")
    s = min(H * 0.92 / im.height, W * 0.5 / im.width)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    x, y = W - im.width - 40, (H - im.height) // 2
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
    sh.putalpha(im.split()[3].point(lambda v: v * (80 if tone == "paper" else 150) // 255))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (x + 10, y + 20))
    canvas.alpha_composite(im, (x, y))
    return x


def text_lines(canvas, lines, tone, max_x, number=None):
    d = ImageDraw.Draw(canvas)
    fg = INK if tone in ("paper", "amber") else PAPER
    x0 = 60
    max_w = max_x - x0 - 30
    rows = []
    for ln in lines:
        size = 150
        plain = ln.replace("*", "")
        while ff(size).getlength(plain) > max_w and size > 56:
            size -= 4
        rows.append((ln, size))
    common = min(s for _, s in rows)  # one size for all lines: uneven sizes look accidental
    rows = [(ln, common) for ln, _ in rows]
    total = sum(int(s * 1.08) for _, s in rows) + (210 if number else 0)
    y = (H - total) // 2 - 10
    if number:
        f = ff(200)
        d.text((x0, y - 20), number, font=f, fill=AMBER if tone != "amber" else INK)
        y += 210
    for ln, size in rows:
        f = ff(size)
        x = x0
        for part, hl in [(p, i % 2 == 1) for i, p in enumerate(re.split(r"\*", ln))]:
            if not part:
                continue
            w = f.getlength(part)
            if hl:
                d.rectangle([x - 12, y + size * 0.10, x + w + 12, y + size * 1.08], fill=AMBER if tone != "amber" else INK)
                d.text((x, y), part, font=f, fill=INK if tone != "amber" else AMBER)
            else:
                d.text((x, y), part, font=f, fill=fg)
            x += w
        y += int(size * 1.08)


def brand_mark(canvas, tone):
    m = africa_mask()
    h = 40
    w = int(m.shape[1] * h / m.shape[0])
    icon = Image.new("RGBA", (w, h), AMBER + (0,))
    icon.putalpha(Image.fromarray(cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)))
    canvas.alpha_composite(icon, (60, H - 40 - h))
    col = INK if tone in ("paper", "amber") else PAPER
    ImageDraw.Draw(canvas).text((60 + w + 12, H - 40 - h + 6), "ATLAS NOIR", font=ff(26, 800), fill=col)


def render(v):
    global AMBER
    AMBER = tuple(v.get("accent", AMBER_DEFAULT))
    canvas, tone = background(v["bg"], v.get("dim"), v.get("focus", 0.5))
    max_x = hero(canvas, v["hero"], tone) if v.get("hero") else W - 60
    text_lines(canvas, v["lines"], tone, max_x, v.get("number"))
    if v.get("brand", True):
        brand_mark(canvas, tone)
    return canvas.convert("RGB")


def main(spec_path):
    spec = yaml.safe_load(open(ROOT / spec_path))
    out = ROOT / "build" / "thumbs"
    out.mkdir(parents=True, exist_ok=True)
    ep = Path(spec_path).parent.name
    imgs = []
    for v in spec["variants"]:
        im = render(v)
        im.save(out / f"{ep}_{v['id']}.png")
        im.resize((320, 180), Image.LANCZOS).save(out / f"{ep}_{v['id']}_phone.png")
        imgs.append(im)
        print(out / f"{ep}_{v['id']}.png")
    sheet = Image.new("RGB", (640 * len(imgs) + 20 * (len(imgs) + 1), 360 + 180 + 60), (36, 36, 36))
    for i, im in enumerate(imgs):
        x = 20 + i * 660
        sheet.paste(im.resize((640, 360), Image.LANCZOS), (x, 20))
        sheet.paste(im.resize((320, 180), Image.LANCZOS), (x, 400))
    sheet.save(out / f"{ep}_thumbs_sheet.jpg", quality=90)


if __name__ == "__main__":
    main(sys.argv[1])
