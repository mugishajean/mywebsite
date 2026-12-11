"""Cut a figure out of its plain studio background (OpenCV GrabCut, no ML model).

    python3 tools/cutout.py assets/ai/C01.png [...]   -> assets/ai/C01_cut.png (RGBA)

The figures in episode/art.yaml are generated on a flat light-grey backdrop,
so the background colour is estimated from the image border, pixels far from
it seed the foreground, and GrabCut refines the boundary. The floor shadow is
removed by treating low-saturation pixels close to the backdrop's luminance as
background. Nothing is downloaded or executed from a model repository.
"""
import sys
from pathlib import Path

import cv2
import numpy as np


def cutout_saturated(img):
    """Mask = saturated pixels (gold, brass, pigment) on a neutral studio backdrop.
    Neutral backdrops *and their cast shadows* are unsaturated, so both drop out."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 1] > 70) & (hsv[..., 2] > 40)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    fg = np.zeros(m.shape, np.float32)
    if cs:
        cv2.fillPoly(fg, [cv2.convexHull(max(cs, key=cv2.contourArea))], 1.0)
        # Keep the hull only near saturated pixels: fills shadow bites inside the
        # object without bridging backdrop between edge tabs.
        near = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
        fg *= near.astype(np.float32)
        # Fill enclosed holes (unsaturated highlights inside the object).
        cs2, _ = cv2.findContours((fg > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        fg = np.zeros_like(fg)
        cv2.drawContours(fg, cs2, -1, 1.0, -1)
    return fg


def cutout(path, hull=False, sat=False):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    if sat:
        fg = cv2.erode(cutout_saturated(img), np.ones((3, 3), np.uint8))
        return _save(path, img, cv2.GaussianBlur(fg, (0, 0), 1.0))
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    # Backdrop model: per-row median of the left/right border strips (handles gradients).
    b = max(8, w // 30)
    border = np.concatenate([lab[:, :b], lab[:, -b:]], axis=1)
    bg_row = np.median(border, axis=1)  # (h, 3)
    dist = np.linalg.norm(lab - bg_row[:, None, :], axis=2)

    mask = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    mask[dist > 28] = cv2.GC_PR_FGD
    mask[dist > 55] = cv2.GC_FGD
    mask[:, :b] = cv2.GC_BGD
    mask[:, -b:] = cv2.GC_BGD
    mask[:b, :] = cv2.GC_BGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)

    # Floor shadow: greyish, near-backdrop pixels in the bottom fifth are background.
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    shadow = (hsv[..., 1] < 40) & (dist < 45)
    shadow[: int(h * 0.8)] = False
    fg[shadow] = 0

    # Keep the largest connected component (drops specks), then feather.
    n, lbl, stats, _ = cv2.connectedComponentsWithStats((fg > 0.5).astype(np.uint8), 8)
    if n > 1:
        keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        fg = (lbl == keep).astype(np.float32)
    if hull:
        # Convex objects (disks, plaques): fill shadow-induced bites with the convex hull.
        cs, _ = cv2.findContours((fg > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cs:
            fg = np.zeros_like(fg)
            cv2.fillPoly(fg, [cv2.convexHull(max(cs, key=cv2.contourArea))], 1.0)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    fg = cv2.erode(fg, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(fg, (0, 0), 1.0)
    return _save(path, img, alpha)


def _save(path, img, alpha):
    rgba = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    rgba[..., 3] = np.clip(alpha * 255, 0, 255).astype(np.uint8)
    ys, xs = np.where(alpha > 0.05)
    if len(ys):
        rgba = rgba[max(0, ys.min() - 4):ys.max() + 4, max(0, xs.min() - 4):xs.max() + 4]
    dst = Path(path).with_name(Path(path).stem + "_cut.png")
    cv2.imwrite(str(dst), rgba)
    print(dst, rgba.shape[1], "x", rgba.shape[0])


if __name__ == "__main__":
    args = sys.argv[1:]
    hull, sat = "--hull" in args, "--sat" in args
    for p in (a for a in args if a not in ("--hull", "--sat")):
        cutout(p, hull, sat)
