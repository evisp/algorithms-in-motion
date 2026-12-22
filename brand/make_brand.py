"""Render the brand assets from code, so they always match the library.

    python brand/make_brand.py

Writes, next to this file:
    banner.png            README header (1600 x 520)
    social-preview.png    GitHub social preview (1280 x 640): Settings > Social preview
    wordmark.png          transparent wordmark, 1200 px wide
    mark-512.png          compact mark, for avatars
    mark-64.png           compact mark, small
    favicon-32.png        compact mark, simplified, for the website later
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from aim import logo, palette as pal, render, text

OUT = Path(__file__).resolve().parent


def background(w: int, h: int) -> np.ndarray:
    """Dark gradient with a faint map grid that fades towards the edges."""
    top, bottom = np.array(pal.bgr255(pal.BG_TOP), np.float32), np.array(pal.bgr255(pal.BG_BOTTOM), np.float32)
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = np.repeat(top * (1 - t) + bottom * t, w, axis=1)
    s, c = render.layer(w, h)
    cell, (r, g, b) = 32, pal.rgb(pal.MAP)
    for x in range(0, w, cell):
        for y in range(0, h, cell):
            d = np.hypot((x + cell / 2 - w / 2) / w, (y + cell / 2 - h / 2) / h)
            c.set_source_rgba(r, g, b, 0.06 * max(0.0, 1 - d / 0.55))
            c.rectangle(x + 1.5, y + 1.5, cell - 3, cell - 3)
            c.fill()
    img = img + render.to_bgr(s).astype(np.float32)
    img += np.random.default_rng(0).uniform(-0.6, 0.6, img.shape).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def lockup(w: int, h: int, word_size: int, label_size: int, tagline: str | None, tag_size: int) -> np.ndarray:
    img = background(w, h)
    word, _ = logo.wordmark(word_size)
    wh, ww = word.shape[:2]
    label = text.font("inter-medium", label_size)
    tag = text.font("inter", tag_size)
    block = wh + label_size * 2.2 + (tag_size * 2.4 if tagline else 0)
    y = int((h - block) / 2)
    render.blend_rgba(img, word, (w - ww) // 2, y)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    yl = y + wh + label_size * 1.9
    text.draw(layer, (w / 2, yl), "ALGORITHMS IN MOTION", label, pal.rgb255(pal.MUTED), tracking=0.3, align="center")
    if tagline:
        text.draw(layer, (w / 2, yl + tag_size * 2.2), tagline, tag, pal.rgb255(pal.MUTED) + (190,), align="center")
    return render.blend_rgba(img, np.array(layer), 0, 0)


def main():
    tagline = "Algorithms, robotics and machine learning, explained in motion. Code included."
    cv2.imwrite(str(OUT / "banner.png"), lockup(1600, 520, 150, 22, tagline, 22))
    cv2.imwrite(str(OUT / "social-preview.png"), lockup(1280, 640, 170, 24, tagline, 21))
    word, _ = logo.wordmark(400)
    Image.fromarray(word).save(OUT / "wordmark.png")
    Image.fromarray(logo.mark(512)).save(OUT / "mark-512.png")
    Image.fromarray(logo.mark(64)).save(OUT / "mark-64.png")
    Image.fromarray(logo.mark(32)).save(OUT / "favicon-32.png")
    for name in ("banner.png", "social-preview.png", "wordmark.png", "mark-512.png", "mark-64.png", "favicon-32.png"):
        print("  saved", OUT / name)


if __name__ == "__main__":
    main()
