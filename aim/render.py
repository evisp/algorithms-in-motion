"""Layers, glow and compositing.

The look of the series comes from three kinds of layer:
  - a static base (background, grid, header, footer), drawn once;
  - an emissive layer for things that give off light (paths, nodes, agents),
    which gets a soft glow;
  - a crisp layer for things that must stay sharp (rings, labels).
Glow is blurred at quarter resolution, then scaled up and added: cheap and soft.
"""
import cairocffi as cairo
import cv2
import numpy as np


def layer(width: int, height: int):
    """A black cairo surface and its context, ready for antialiased drawing."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_BEST)
    c.set_source_rgb(0, 0, 0)
    c.paint()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    return s, c


def to_bgr(surface) -> np.ndarray:
    """A cairo surface as an OpenCV BGR image (cairo stores BGRA in memory)."""
    surface.flush()
    h, w = surface.get_height(), surface.get_width()
    a = np.ndarray((h, w, 4), np.uint8, buffer=surface.get_data())
    return a[:, :, :3].copy()


def glow(emissive: np.ndarray, near: float = 2.2, far: float = 7.0,
         near_gain: float = 1.1, far_gain: float = 0.9) -> np.ndarray:
    """Soft light around bright pixels: two blurs at quarter size, added."""
    h, w = emissive.shape[:2]
    small = cv2.resize(emissive, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    g = cv2.addWeighted(cv2.GaussianBlur(small, (0, 0), near), near_gain,
                        cv2.GaussianBlur(small, (0, 0), far), far_gain, 0)
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)


def add(*images: np.ndarray) -> np.ndarray:
    """Saturating sum of BGR images (light adds up)."""
    out = images[0]
    for im in images[1:]:
        out = cv2.add(out, im)
    return out


def scale(img: np.ndarray, factor: float) -> np.ndarray:
    """Brightness times factor (for fades)."""
    return cv2.convertScaleAbs(img, alpha=factor)


def blend_rgba(dst: np.ndarray, rgba: np.ndarray, x: int, y: int, alpha: float = 1.0) -> np.ndarray:
    """Alpha-blend an RGBA image (Pillow order) onto a BGR image, in place, at (x, y)."""
    if alpha <= 0:
        return dst
    h, w = rgba.shape[:2]
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return dst
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (src[:, :, 3:4].astype(np.float32) / 255.0) * alpha
    region = dst[y0:y1, x0:x1].astype(np.float32)
    color = src[:, :, 2::-1].astype(np.float32)  # RGB -> BGR
    dst[y0:y1, x0:x1] = (region * (1 - a) + color * a).astype(np.uint8)
    return dst
