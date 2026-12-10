"""ATLAS NOIR thumbnail generator (1280x720 PNG, YouTube's recommended size).

    python3 tools/thumbnail.py episodes/ep01_stolen/thumbs.yaml

Spec (one or more variants for A/B testing):
    variants:
      - id: A
        lang: en
        bg: assets/pd/ep01/kumasi_burning.jpg       # dimmed, desaturated backdrop
        hero: assets/pd/ep01/benin_head.png         # optional; RGBA cut-out or photo
        hero_side: right
        number: 7                                   # optional big gold numeral
        lines:                                      # 1-3 lines, heavy caps
          - [{text: "STOLEN", color: red}]
          - [{text: "FROM", color: bone}, {text: "AFRICA", color: gold}]

Design rules baked in:
- At most 3 short lines. They must read at phone size (about 160 px wide).
- One accent colour per thumbnail, and one hero image.
- A consistent corner mark (the compass emblem + ATLAS NOIR) for recognition.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kp.brand import BRAND, africa_mask  # noqa: E402
from kp.config import FONTS  # noqa: E402

W, H = 1280, 720
COL = {"bone": (240, 232, 214), "gold": (232, 186, 82), "red": (214, 58, 44)}


def heavy(size):
    f = ImageFont.truetype(str(FONTS["sans"]), size)
    try:
        f.set_variation_by_axes([900])
    except Exception:
        pass
    return f


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * s + 0.5), int(img.height * s + 0.5)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def backdrop(path):
    img = cover(Image.open(ROOT / path).convert("RGB"), W, H)
    a = np.asarray(img, np.float32) / 255
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    a = lum[..., None] * 0.55 + a * 0.45                      # desaturate
    a *= np.array([1.0, 0.93, 0.82], np.float32)               # warm
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    grad = np.clip(1.15 - xx / W * 0.2, 0, 1)                  # darker on the text side
    a *= (0.42 * grad)[..., None]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    a *= (1 - 0.9 * d ** 2)[..., None]
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).convert("RGBA")


def place_hero(canvas, path, side):
    img = Image.open(ROOT / path)
    target_h = int(H * 0.96)
    if img.mode == "RGBA":
        # Cap cut-outs at 46% of the width so they never collide with the text column.
        s = min(target_h / img.height, W * 0.46 / img.width)
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
        x = W - img.width - 36 if side == "right" else 36
        # Tall figures stand on the bottom edge; compact objects are centred.
        y = H - img.height if img.height > H * 0.9 else (H - img.height) // 2
        glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ga = img.split()[3].filter(ImageFilter.GaussianBlur(24))
        gl = Image.new("RGBA", img.size, (232, 186, 82, 0))
        gl.putalpha(ga.point(lambda v: v * 120 // 255))
        glow.alpha_composite(gl, (x, y))
        canvas.alpha_composite(glow)
        canvas.alpha_composite(img, (x, y))
    else:
        img = img.convert("RGB")
        w = int(W * 0.5)
        img = cover(img, w, H).convert("RGBA")
        ramp = np.linspace(0, 1, w, dtype=np.float32) if side == "right" else np.linspace(1, 0, w, dtype=np.float32)
        a = (np.clip(ramp * 2.2, 0, 1) ** 1.5 * 255).astype(np.uint8)
        img.putalpha(Image.fromarray(np.tile(a, (H, 1))))
        canvas.alpha_composite(img, (W - w if side == "right" else 0, 0))


def draw_lines(canvas, lines, side, number=None):
    d = ImageDraw.Draw(canvas)
    x0 = 56 if side == "right" else W // 2 + 20
    max_w = W * 0.56
    y = 70
    if number is not None:
        fn = ImageFont.truetype(str(FONTS["display"]), 230)
        try:
            fn.set_variation_by_axes([900])
        except Exception:
            pass
        d.text((x0 - 6, y - 30), str(number), font=fn, fill=COL["gold"], stroke_width=4, stroke_fill=(20, 16, 12))
        y += 220
    for line in lines:
        size = 132
        while True:
            f = heavy(size)
            widths = [f.getlength(seg["text"] + " ") for seg in line]
            if sum(widths) <= max_w or size <= 60:
                break
            size -= 6
        x = x0
        for seg, w in zip(line, widths):
            d.text((x, y), seg["text"], font=f, fill=COL[seg.get("color", "bone")],
                   stroke_width=max(3, size // 26), stroke_fill=(10, 8, 6))
            x += w
        y += int(size * 1.02)


def corner_mark(canvas):
    m = africa_mask()
    h = 44
    w = int(m.shape[1] * h / m.shape[0])
    icon = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)
    ic = Image.new("RGBA", (w, h), (*BRAND["gold"], 0))
    ic.putalpha(Image.fromarray(icon))
    x, y = 40, H - 40 - h
    canvas.alpha_composite(ic, (x, y))
    f = ImageFont.truetype(str(FONTS["display"]), 30)
    ImageDraw.Draw(canvas).text((x + w + 12, y + 6), BRAND["name"], font=f, fill=(*BRAND["bone"], 235))


def render(v):
    canvas = backdrop(v["bg"])
    side = v.get("hero_side", "right")
    if v.get("hero"):
        place_hero(canvas, v["hero"], side)
    draw_lines(canvas, v["lines"], side, v.get("number"))
    corner_mark(canvas)
    return canvas.convert("RGB")


def main(spec_path):
    spec = yaml.safe_load(open(ROOT / spec_path))
    out_dir = ROOT / "build" / "thumbs"
    out_dir.mkdir(parents=True, exist_ok=True)
    for v in spec["variants"]:
        img = render(v)
        p = out_dir / f"{Path(spec_path).parent.name}_{v['id']}.png"
        img.save(p)
        small = img.resize((320, 180), Image.LANCZOS)  # phone-size check
        small.save(out_dir / f"{Path(spec_path).parent.name}_{v['id']}_phone.png")
        print(p)


if __name__ == "__main__":
    main(sys.argv[1])
