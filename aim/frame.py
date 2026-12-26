"""The branded frame every video shares.

    ┌──────────────────────────────────────┐
    │ ALGORITHMS IN MOTION             #01 │  header
    │                                      │
    │               stage                  │  the animation lives here
    │                                      │
    │ Title (the hook)          Name  [i]  │  footer
    │ Subtitle (the algorithm)             │
    └──────────────────────────────────────┘

Default size is 1080x1350 (4:5), which takes the most room in the LinkedIn feed.
"""
from dataclasses import dataclass
from functools import cached_property

import cv2
import numpy as np
from PIL import Image

from . import logo
from . import palette as pal
from . import text
from .render import blend_rgba


@dataclass
class Frame:
    number: int
    title: str
    subtitle: str
    author: str = "Evis Plaku"
    width: int = 1080
    height: int = 1350
    header: int = 110
    footer: int = 190
    margin: int = 64
    label: str = ""          # shown instead of "#NN" in the header, e.g. "EXTRA"

    # ------------------------------------------------------------ geometry
    @property
    def stage(self) -> tuple[int, int, int, int]:
        """(x, y, width, height) of the area between header and footer."""
        return 0, self.header, self.width, self.height - self.header - self.footer

    def to_px(self, x: float, y: float) -> tuple[float, float]:
        """World coordinates (0..1, y pointing up) to pixels inside the stage."""
        x0, y0, w, h = self.stage
        return x0 + x * w, y0 + (1 - y) * h

    # ------------------------------------------------------------ layers
    def background(self) -> np.ndarray:
        """Vertical gradient with a soft vignette (BGR, a fresh copy)."""
        return self._background.copy()

    @cached_property
    def _background(self) -> np.ndarray:
        top = np.array(pal.bgr255(pal.BG_TOP), np.float32)
        bottom = np.array(pal.bgr255(pal.BG_BOTTOM), np.float32)
        t = np.linspace(0, 1, self.height, dtype=np.float32)[:, None, None]
        img = top * (1 - t) + bottom * t
        img = np.repeat(img, self.width, axis=1)
        yy, xx = np.mgrid[0:self.height, 0:self.width].astype(np.float32)
        d = np.sqrt(((xx - self.width / 2) / self.width) ** 2
                    + ((yy - self.height * 0.48) / self.height) ** 2)
        img *= (1 - 0.45 * np.clip((d - 0.28) / 0.45, 0, 1))[:, :, None]
        img += np.random.default_rng(0).uniform(-0.6, 0.6, img.shape).astype(np.float32)  # no banding
        return np.clip(img, 0, 255).astype(np.uint8)

    @cached_property
    def chrome(self) -> np.ndarray:
        """Header and footer as one transparent RGBA layer."""
        img = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        muted, title_c = pal.rgb255(pal.MUTED), pal.rgb255(pal.TEXT)
        m, W, H = self.margin, self.width, self.height

        label = text.font("inter-medium", 23)
        text.draw(img, (m, 68), "ALGORITHMS IN MOTION", label, muted, tracking=0.24)
        text.draw(img, (W - m, 68), self.label or f"#{self.number:02d}", label, muted,
                  tracking=0.08, align="right")

        word, _ = logo.wordmark(40, ring=False)
        wh, ww = word.shape[:2]
        gap = 18
        author = text.font("inter", 22)
        right_w = ww + gap + text.width(self.author, author)
        max_w = W - 2 * m - right_w - 48
        top = H - self.footer
        text.draw(img, (m, top + 86), self.title, text.fit(self.title, "inter-medium", 46, max_w),
                  title_c)
        text.draw(img, (m, top + 132), self.subtitle, text.fit(self.subtitle, "inter", 25, max_w),
                  muted)

        mx, my = W - m - ww, top + 52
        img.alpha_composite(Image.fromarray(word), (int(mx), int(my)))
        base_y = my + wh - 0.06 * 40 - 1          # the wordmark's baseline
        text.draw(img, (mx - gap, base_y), self.author, author, muted, align="right")
        return np.array(img)

    def base(self) -> np.ndarray:
        """Background plus header and footer (BGR, a fresh copy)."""
        return blend_rgba(self.background(), self.chrome, 0, 0).copy()

    def fit_check(self) -> list[str]:
        """Warnings when title or subtitle had to shrink to fit."""
        out = []
        for line, name, size in ((self.title, "inter-medium", 46), (self.subtitle, "inter", 25)):
            if text.width(line, text.font(name, size)) > self.width - 2 * self.margin - 250:
                out.append(f"'{line}' was shrunk to fit; consider a shorter line")
        return out


def stage_mask(frame: Frame) -> np.ndarray:
    """A 0/1 mask of the stage area, to keep effects out of header and footer."""
    m = np.zeros((frame.height, frame.width), np.uint8)
    x0, y0, w, h = frame.stage
    m[y0:y0 + h, x0:x0 + w] = 1
    return cv2.merge([m, m, m])
