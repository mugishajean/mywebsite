"""Paths, palette and typography for the Kongo pilot renderer.

Everything visual that should stay constant across an episode lives here, so a
new episode can swap the palette without touching component code.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets" / "src"
NE_DIR = ASSETS / "ne"
FONT_DIR = ASSETS / "fonts"
PD_DIR = ASSETS / "pd"
CACHE = ROOT / "cache"
BUILD = ROOT / "build"

# Bump when component code changes in a way that should invalidate cached clips.
CODE_VERSION = "0.6"

PAPER = PD_DIR / "pigafetta1591_paper.jpg"

FONTS = {
    # All SIL Open Font License (licence texts sit next to the font files).
    "serif": FONT_DIR / "ebgaramond_EBGaramondwght.ttf",
    "serif_italic": FONT_DIR / "ebgaramond_EBGaramond-Italicwght.ttf",
    "smallcaps": FONT_DIR / "cormorantsc_CormorantSC-Bold.ttf",
    "smallcaps_semi": FONT_DIR / "cormorantsc_CormorantSC-SemiBold.ttf",
    "display": FONT_DIR / "cinzel_Cinzelwght.ttf",
    "brush": FONT_DIR / "kaushanscript_KaushanScript-Regular.ttf",
    "sans": FONT_DIR / "sourcesans3_SourceSans3wght.ttf",
}

# Variable-font weights (axis value) to instantiate.
FONT_WEIGHTS = {"serif": 600, "serif_italic": 500, "display": 600, "sans": 500}

# Colours are RGB tuples. Overlay colours stay outside the grade so they keep
# their saturation, as in the reference channel.
PAL = {
    "tag_yellow": (233, 196, 72),
    "tag_text": (28, 22, 16),
    "subtag_bg": (32, 29, 27),
    "subtag_text": (232, 222, 200),
    "plaque_red": (146, 50, 36),
    "plaque_text": (246, 234, 212),
    "plaque_sub": (232, 205, 178),
    "chip_bg": (24, 23, 23),
    "chip_rule": (196, 164, 92),
    "chip_text": (240, 230, 208),
    "route": (240, 214, 150),
    "route_dark": (40, 32, 24),
    "ring": (246, 236, 214),
    "ring_dark": (30, 26, 22),
    "card_bg": (66, 78, 88),
    "cream": (241, 232, 212),
    "gold": (210, 172, 88),
    "fill_kongo": (178, 64, 44),
    "sea_shallow": (120, 146, 156),
    "sea_deep": (46, 66, 80),
    "land": (206, 186, 148),
    "river": (84, 112, 126),
    "coast": (58, 52, 44),
}

# Default grade: desaturate and split-tone mixed sources into one look.
GRADE = {"sat": 0.72, "tone": 0.32, "contrast": 0.12, "lift": 0.03, "grain": 0.010}
