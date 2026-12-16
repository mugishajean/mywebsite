"""Preview a thumbnail + title pair the way a viewer meets it: in a video feed.

    python3 tools/feed_mock.py build/thumbs/kq01_M1_backinred.png "Title..." MJF build/thumbs/kq01_M1_feed.png

Draws a generic dark-mode feed: a desktop-size card and a phone-size card side by side,
with the title wrapped the way feeds wrap it (2 lines, then truncated with an ellipsis).
It is a layout check, not a copy of any platform's interface: no platform logos or icons.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FD = ROOT / "assets" / "src" / "fonts"
BG, FG, SUB = (15, 15, 15), (241, 241, 241), (170, 170, 170)


def font(size, wght=600):
    f = ImageFont.truetype(str(FD / "librefranklin_LibreFranklin.ttf"), size)
    try:
        f.set_variation_by_axes([wght])
    except Exception:
        pass
    return f


def wrap(text, f, width, max_lines=2):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while f.getlength(lines[-1] + "…") > width:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def avatar(d, x, y, r, name):
    d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=(14, 20, 30))
    d.polygon([(x + r * 0.62, y + r * 1.45), (x + r * 0.9, y + r * 0.55), (x + r * 1.08, y + r * 0.55),
               (x + r * 0.8, y + r * 1.45)], fill=(255, 205, 64))


def card(canvas, thumb, title, channel, x, y, w, scale):
    d = ImageDraw.Draw(canvas)
    h = int(w * 9 / 16)
    t = thumb.resize((w, h), Image.LANCZOS)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], int(12 * scale), fill=255)
    canvas.paste(t, (x, y), m)
    ty = y + h + int(12 * scale)
    r = int(18 * scale)
    avatar(d, x, ty, r, channel)
    tx = x + 2 * r + int(12 * scale)
    ft = font(int(20 * scale), 650)
    for ln in wrap(title, ft, w - (tx - x)):
        d.text((tx, ty), ln, font=ft, fill=FG)
        ty += int(26 * scale)
    d.text((tx, ty + int(4 * scale)), channel, font=font(int(16 * scale), 500), fill=SUB)


def main(thumb_path, title, channel, out):
    thumb = Image.open(ROOT / thumb_path).convert("RGB")
    # Approximate proportions of common dark-mode feeds (points, at 2x):
    #  desktop home grid card ~360 wide, title ~16 px;  phone full-width ~390 wide, title ~15 px;
    #  desktop "up next" sidebar: 168-wide thumb with the title beside it, ~14 px.
    W, H = 1640, 900
    c = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(c)
    d.text((40, 24), "Desktop home grid", font=font(18, 700), fill=SUB)
    card(c, thumb, title, channel, 40, 64, 720, 1.6)
    d.text((820, 24), "Phone, full width", font=font(18, 700), fill=SUB)
    card(c, thumb, title, channel, 820, 64, 780, 1.5)
    # sidebar: thumb left, title right
    sx, sy, tw = 40, 700, 168 * 2
    d.text((sx, sy - 34), "Desktop sidebar ('up next')", font=font(18, 700), fill=SUB)
    th = int(tw * 9 / 16)
    c.paste(thumb.resize((tw, th), Image.LANCZOS), (sx, sy))
    ft = font(28, 650)
    yy = sy
    for ln in wrap(title, ft, 400):
        d.text((sx + tw + 16, yy), ln, font=ft, fill=FG)
        yy += 36
    d.text((sx + tw + 16, yy + 4), channel, font=font(24, 500), fill=SUB)
    c = c.crop((0, 0, W, sy + th + 30))
    c.save(ROOT / out)
    print(ROOT / out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
