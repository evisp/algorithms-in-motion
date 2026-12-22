"""Fonts and text drawing.

The fonts ship with the package (aim/fonts, SIL Open Font License), so every
machine renders exactly the same text:
  - Sora Medium: the AiM wordmark only
  - Inter Regular / Medium: everything else
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parent / "fonts"
FILES = {
    "sora": "Sora-Medium.ttf",
    "inter": "Inter-Regular.ttf",
    "inter-medium": "Inter-Medium.ttf",
}


@lru_cache(maxsize=64)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FILES[name]), size)


def width(text: str, fnt: ImageFont.FreeTypeFont, tracking: float = 0.0) -> float:
    """Width of a line of text in px; tracking is extra space per letter, in em."""
    if not tracking:
        return fnt.getlength(text)
    return sum(fnt.getlength(c) for c in text) + tracking * fnt.size * (len(text) - 1)


def draw(img: Image.Image, xy: tuple[float, float], text: str, fnt: ImageFont.FreeTypeFont,
         fill, tracking: float = 0.0, align: str = "left") -> None:
    """Draw one line with its baseline at xy[1]. align: left | center | right."""
    x, y = xy
    w = width(text, fnt, tracking)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    d = ImageDraw.Draw(img)
    if not tracking:
        d.text((x, y), text, font=fnt, fill=fill, anchor="ls")
        return
    for c in text:
        d.text((x, y), c, font=fnt, fill=fill, anchor="ls")
        x += fnt.getlength(c) + tracking * fnt.size


def fit(text: str, name: str, size: int, max_width: float, tracking: float = 0.0,
        min_size: int = 18) -> ImageFont.FreeTypeFont:
    """The largest font (up to size) whose line fits in max_width."""
    while size > min_size and width(text, font(name, size), tracking) > max_width:
        size -= 1
    return font(name, size)
