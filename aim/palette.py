"""The night map palette.

Every color has ONE meaning across the whole series, so viewers learn to read
the animations: gold is always the answer, coral is always risk.
Use at most five colors in one animation, background and text included.
"""

BG_TOP = "#0E1116"      # background, top of the frame
BG_BOTTOM = "#090B0F"   # background, bottom of the frame
MAP = "#8F9EB3"         # grid and map, always at low opacity (3-9%)

EXPLORE = "#3DD6C6"     # teal: exploration, search, learning in progress
ANSWER = "#F5C451"      # gold: the solution, the path found, the best result
RISK = "#FF5D73"        # coral: obstacles, errors, risk
AGENT = "#EEF2F6"       # white: the robot or agent
COMPARE = "#A78BFA"     # violet: a second series when comparing methods

TEXT = "#F5EEDC"        # titles
MUTED = "#9EADC2"       # subtitles, labels, header and footer


def rgb(hex_color: str) -> tuple[float, float, float]:
    """'#RRGGBB' -> (r, g, b) floats in 0..1, for cairo."""
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb255(hex_color: str) -> tuple[int, int, int]:
    """'#RRGGBB' -> (r, g, b) ints in 0..255, for Pillow."""
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def bgr255(hex_color: str) -> tuple[int, int, int]:
    """'#RRGGBB' -> (b, g, r) ints in 0..255, for OpenCV."""
    r, g, b = rgb255(hex_color)
    return (b, g, r)


def mix(a: str, b: str, t: float) -> tuple[float, float, float]:
    """Blend two hex colors (t=0 -> a, t=1 -> b), as cairo floats."""
    ra, rb = rgb(a), rgb(b)
    return tuple(x + (y - x) * t for x, y in zip(ra, rb))
