"""aim: the shared library behind Algorithms in Motion.

Every entry imports its look from here (palette, fonts, frame, logo,
rendering and export), so all videos share one brand without copying code.
"""
from . import easing, export, logo, palette, render, text
from .frame import Frame

__all__ = ["Frame", "easing", "export", "logo", "palette", "render", "text"]
