"""#NN Title of the entry.

Starter entry: copy this folder to entries/NN-short-name/ and replace the demo.
The demo shows the minimum: an agent (white) moves to a goal (gold), leaving an
exploration trail (teal), inside the branded frame, ending with the logo sting.

    python main.py keyframes      # stills in media/
    python main.py video          # MP4 and GIF in media/
    python main.py preview 3.0    # one frame -> media/preview.png
"""
import math
import sys
from pathlib import Path

import numpy as np

from aim import Frame, export, logo, palette as pal, render
from aim.easing import ease_in_out, phase

# ============================================================ Things to tweak
FPS = 24
DURATION = 8.0
MEDIA = Path(__file__).resolve().parent / "media"
FRAME = Frame(number=99, title="Your hook goes here.", subtitle="Name of the algorithm")

START, GOAL = (0.15, 0.2), (0.85, 0.8)
T = dict(move=(0.6, 4.6), sting=5.6, fade=(7.6, 8.0))


# ============================================================ The algorithm
def simulate(n: int = 200):
    """Run the algorithm ONCE and record its states. Here: a curved path to the goal."""
    s = np.linspace(0, 1, n)
    x = START[0] + (GOAL[0] - START[0]) * s
    y = START[1] + (GOAL[1] - START[1]) * s + 0.12 * np.sin(math.pi * s)
    return np.stack([x, y], 1)


# ============================================================ Drawing
class Scene:
    def __init__(self):
        self.states = simulate()
        self.base = FRAME.base()                 # header + footer, drawn once
        self.sting = logo.Sting(FRAME, start=T["sting"])

    def render(self, t: float) -> np.ndarray:
        em, c = render.layer(FRAME.width, FRAME.height)
        f = ease_in_out(phase(t, *T["move"]))
        k = max(1, int(f * (len(self.states) - 1)))

        c.set_source_rgba(*pal.rgb(pal.EXPLORE), 0.9)          # teal trail
        c.set_line_width(3)
        c.move_to(*FRAME.to_px(*self.states[0]))
        for p in self.states[1:k + 1]:
            c.line_to(*FRAME.to_px(*p))
        c.stroke()

        gx, gy = FRAME.to_px(*GOAL)                             # gold goal
        c.set_source_rgb(*pal.rgb(pal.ANSWER))
        c.arc(gx, gy, 10 + 4 * (f >= 1), 0, 2 * math.pi)
        c.fill()

        ax, ay = FRAME.to_px(*self.states[k])                   # white agent
        c.set_source_rgb(*pal.rgb(pal.AGENT))
        c.arc(ax, ay, 7, 0, 2 * math.pi)
        c.fill()

        emissive = render.to_bgr(em)
        out = render.add(self.base, emissive, render.glow(emissive))
        out = self.sting.apply(out, t)
        fade = 1 - ease_in_out(phase(t, *T["fade"]))
        return out if fade >= 1 else render.scale(out, fade)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    scene = Scene()
    if mode == "keyframes":
        export.stills(scene.render, {"key1_start": 1.0, "key2_middle": 3.0, "key3_result": 5.0,
                                     "cover": 5.0}, MEDIA)
    elif mode == "preview":
        export.stills(scene.render, {"preview": float(sys.argv[2]) if len(sys.argv) > 2 else 3.0}, MEDIA)
    elif mode == "video":
        export.video(scene.render, DURATION, FPS, (FRAME.width, FRAME.height),
                     MEDIA / "NN-short-name.mp4", MEDIA / "NN-short-name.gif")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
