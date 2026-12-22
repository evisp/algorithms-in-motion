"""The AiM logo: a wordmark in Sora whose i carries a gold target.

  - wordmark(): "AiM" with the gold dot (and its thin safety ring) on the i
  - mark():     the compact mark, an i stem under a gold target
  - Sting:      the short logo animation that closes every video

Shapes are drawn at 4x and scaled down, so edges stay smooth.
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import palette as pal
from . import text
from .easing import ease_in_out, phase, pop

SS = 4                      # supersampling factor
TRACKING = 0.045            # extra letter spacing, in em
I_DOT = (150.5, 682.0)      # centre of Sora's own i-dot, in font units (1000 per em)
DOT_R, RING_R, RING_W = 0.077, 0.132, 0.0114   # gold dot, ring radius and stroke, in em


def _layout(size: float):
    """x position of each letter and the dot centre, for a font of `size` px."""
    fnt = text.font("sora", round(size))
    xs, x = [], 0.0
    for ch in "AiM":
        xs.append(x)
        x += fnt.getlength(ch) + TRACKING * size
    total = x - TRACKING * size
    dot = (xs[1] + I_DOT[0] / 1000 * size, -I_DOT[1] / 1000 * size)  # relative to baseline
    return fnt, xs, total, dot


def wordmark(size: int, color: str = pal.TEXT, gold: str = pal.ANSWER,
             dot: bool = True, ring: bool = True):
    """Render the wordmark. Returns (RGBA numpy image, info) where info holds the
    dot centre and radii in output pixels, for animating the dot yourself."""
    s = size * SS
    fnt, xs, total, (dx, dy) = _layout(s)
    pad = 0.06 * s
    top = (I_DOT[1] / 1000 + RING_R) * s            # ring is the highest point
    w, h = int(total + 2 * pad), int(top + 2 * pad)
    base = top + pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for ch, x in zip("AiM", xs):
        d.text((pad + x, base), ch, font=fnt, fill=pal.rgb255(color), anchor="ls")
    cx, cy = pad + dx, base + dy
    if ring:
        r, wd = RING_R * s, max(1, round(RING_W * s))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=pal.rgb255(gold) + (180,), width=wd)
    if dot:
        r = DOT_R * s
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=pal.rgb255(gold))
    img = img.resize((w // SS, h // SS), Image.LANCZOS)
    info = {"dot": (cx / SS, cy / SS), "dot_r": DOT_R * size, "ring_r": RING_R * size,
            "ring_w": RING_W * size}
    return np.array(img), info


def mark(size: int, stem: str = pal.TEXT, gold: str = pal.ANSWER, ring: bool | None = None):
    """The compact mark (an i stem under a gold target) as an RGBA numpy image.
    Below 48 px the ring is dropped and the shapes get bolder, to stay legible."""
    if ring is None:
        ring = size >= 48
    s = size * SS
    u = s / 120                                     # designed on a 120-unit grid
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sw = (16 if ring else 24) * u
    d.rounded_rectangle((60 * u - sw / 2, 56 * u, 60 * u + sw / 2, 106 * u), radius=3 * u,
                        fill=pal.rgb255(stem))
    r = (11 if ring else 14) * u
    if ring:
        rr = 19 * u
        d.ellipse((60 * u - rr, 30 * u - rr, 60 * u + rr, 30 * u + rr),
                  outline=pal.rgb255(gold) + (190,), width=max(1, round(2.5 * u)))
    d.ellipse((60 * u - r, 30 * u - r, 60 * u + r, 30 * u + r), fill=pal.rgb255(gold))
    return np.array(img.resize((size, size), Image.LANCZOS))


def _circle(img, center, radius, bgr, thickness=-1, alpha=1.0):
    """Antialiased circle with sub-pixel precision, optionally translucent."""
    if radius <= 0.3 or alpha <= 0:
        return
    sh = 4
    c = (int(round(center[0] * 2 ** sh)), int(round(center[1] * 2 ** sh)))
    r = int(round(radius * 2 ** sh))
    if alpha >= 1:
        cv2.circle(img, c, r, bgr, thickness, cv2.LINE_AA, sh)
        return
    over = img.copy()
    cv2.circle(over, c, r, bgr, thickness, cv2.LINE_AA, sh)
    cv2.addWeighted(over, alpha, img, 1 - alpha, 0, dst=img)


class Sting:
    """Closes a video: the stage fades to the background, the wordmark fades in,
    and its gold dot pops onto the i, followed by its ring.

    sting = Sting(frame, start=11.0); frame_img = sting.apply(frame_img, t)
    """

    def __init__(self, frame, start: float, duration: float = 1.6, size: int | None = None):
        self.frame, self.start, self.duration = frame, start, duration
        x0, y0, w, h = frame.stage
        size = size or int(w * 0.21)
        self.word, self.info = wordmark(size, dot=False, ring=False)
        wh, ww = self.word.shape[:2]
        self.x, self.y = int(x0 + (w - ww) / 2), int(y0 + (h - wh) / 2)
        self.bg = frame.background()[y0:y0 + h, x0:x0 + w]

    def apply(self, img: np.ndarray, t: float) -> np.ndarray:
        from .render import blend_rgba
        u = t - self.start
        if u <= 0:
            return img
        x0, y0, w, h = self.frame.stage
        fade = ease_in_out(phase(u, 0.0, 0.45))
        stage = img[y0:y0 + h, x0:x0 + w]
        img[y0:y0 + h, x0:x0 + w] = cv2.addWeighted(stage, 1 - fade, self.bg, fade, 0)
        blend_rgba(img, self.word, self.x, self.y, ease_in_out(phase(u, 0.3, 0.75)))
        cx, cy = self.x + self.info["dot"][0], self.y + self.info["dot"][1]
        gold = pal.bgr255(pal.ANSWER)
        k = pop(phase(u, 0.7, 1.1))
        _circle(img, (cx, cy), self.info["dot_r"] * k, gold)
        ring = ease_in_out(phase(u, 0.85, 1.3))
        _circle(img, (cx, cy), self.info["ring_r"] * (0.6 + 0.4 * ring), gold,
                thickness=max(1, round(self.info["ring_w"] * 1.4)), alpha=0.7 * ring)
        return img
