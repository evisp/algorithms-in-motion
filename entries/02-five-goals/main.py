"""#02 5 goals at once.

A robot sits in a potential field: every goal pulls it like a spring.
Act 1: all five goals pull at once. The pulls cancel out and the robot stops at
their average, which is empty space. Act 2: the same robot, with the same gain and
the same speed limit, follows one goal at a time, and reaches all five.

    python main.py keyframes      # three stills and the cover in media/
    python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
    python main.py preview 3.8    # one frame at t = 3.8 s -> media/preview.png
    SEED=5 python main.py video   # a different tremble
"""
import math
import os
import random
import sys
from pathlib import Path

import cairocffi as cairo
import numpy as np
from PIL import Image

from aim import Frame, export, logo, palette as pal, render, text
from aim.easing import ease_in_out, ease_out, phase, pop

# ============================================================ Things to tweak
SEED = int(os.environ.get("SEED", "1"))   # which tremble you get
GAIN = 4.0                               # spring strength of each pull, per second
MAX_SPEED = 0.35                         # speed limit (map widths per second), same in both acts
ARRIVE_RADIUS = 0.035                    # this close to a goal counts as reached
NOISE = 0.04                             # each pull wobbles by about 4%, so the stuck robot trembles
NOISE_TIME = 0.06                        # seconds a wobble takes to change (smooth, not jagged)
SWITCH_TIME = 0.35                       # seconds to move the weight from one goal to the next

# Goals in a loose, uneven ring (x, y in 0..1, y up), and the order of Act 2
GOALS = {"Sleep": (0.481, 0.790), "Gym": (0.774, 0.608), "Save": (0.665, 0.287),
         "Learn": (0.342, 0.264), "Read": (0.244, 0.601)}
ORDER = ["Sleep", "Gym", "Save", "Learn", "Read"]
ACT1_WEIGHTS = {"Sleep": 1, "Gym": 1, "Save": 1, "Learn": 1, "Read": 1}   # how hard each goal pulls in Act 1
START = (0.096, 0.374)                   # the robot starts near the left edge

FPS = 24
DURATION = 14.0                          # seconds, including the logo sting
SIM_HZ = 240                             # simulation steps per second
MEDIA = Path(__file__).resolve().parent / "media"

FRAME = Frame(number=2,
              title="5 goals at once.",
              subtitle="Potential fields: when every pull cancels out")
CLOSING = "Focus is a planning strategy."

# Look
GOAL_R = 30                              # goal ring radius, px
LABEL_SIZE = 40                          # goal labels, px
N_PARTICLES = 420                        # streamline particles
FLOW_SPEED = 0.07                        # how fast the streamlines flow (map widths per second)
STREAK = 0.55                            # seconds of history in each streamline

# Timeline (seconds)
T = dict(appear=(0.0, 0.5), pull=(0.5, 0.8), act2=4.5, key=(4.5, 5.3), stuck=(3.0, 4.4),
         closing=(10.0, 10.6), sting=12.0, fade=(13.6, 14.0))


# ============================================================ The algorithm: potential field
def run_potential_field(seed: int):
    """Simulate the robot once and record every state.

    Each goal i pulls the robot like a spring:  pull_i = w_i * (g_i - p).
    Each step:
      1. set the weights: Act 1 all at once (ACT1_WEIGHTS); Act 2 one goal at a time,
         easing every change so the field turns smoothly,
      2. add up the pulls:  velocity = GAIN * sum(w_i * (g_i - p)),
         where each pull wobbles slightly (a seeded noise of about NOISE),
      3. limit the speed to MAX_SPEED (the same in both acts),
      4. move,
      5. in Act 2, when within ARRIVE_RADIUS of the active goal: it is reached,
         and the weight moves on to the next goal.
    The pulls cancel out where velocity = 0, at the weighted average of the goals
    sum(w_i * g_i) / sum(w_i). With springs, that point is the field's only
    minimum: the robot is not trapped by a bump, it is exactly where it was sent.
    """
    rng = np.random.default_rng(seed)
    g = np.array([GOALS[name] for name in ORDER])       # goals, in Act 2 order
    w_all = np.array([ACT1_WEIGHTS[name] for name in ORDER], float)
    dt, n = 1 / SIM_HZ, int(DURATION * SIM_HZ) + 1
    p, wobble = np.array(START, float), np.zeros(5)
    w_from, w_to, w_start, w_len = np.zeros(5), w_all, T["pull"][0], T["pull"][1] - T["pull"][0]
    active, reached = None, {}
    pos, weights = np.zeros((n, 2)), np.zeros((n, 5))
    for k in range(n):
        t = k * dt
        if active is None and t >= T["act2"]:              # 1. Act 2 begins: focus on the first goal
            w_from, w_to, w_start, w_len = w_all, np.eye(5)[0], t, T["key"][1] - T["key"][0]
            active = 0
        w = w_from + (w_to - w_from) * ease_in_out(phase(t, w_start, w_start + w_len))
        wobble += -wobble * dt / NOISE_TIME + NOISE * math.sqrt(2 * dt / NOISE_TIME) * rng.standard_normal(5)
        v = GAIN * ((w * (1 + wobble))[:, None] * (g - p)).sum(0)   # 2. sum of the (wobbly) pulls
        speed = np.linalg.norm(v)
        if speed > MAX_SPEED:                              # 3. speed limit
            v *= MAX_SPEED / speed
        if t >= T["pull"][0]:                              # 4. move
            p = p + v * dt
        if active is not None and active not in reached and np.linalg.norm(g[active] - p) < ARRIVE_RADIUS:
            reached[active] = t                            # 5. goal reached
            if active + 1 < len(g):
                w_from, w_to, w_start, w_len = w.copy(), np.eye(5)[active + 1], t, SWITCH_TIME
                active += 1
        pos[k], weights[k] = p, w
    return pos, weights, [reached.get(i) for i in range(len(g))]


def report(pos, weights, reach_times):
    """Print the two results the entry promises."""
    g = np.array([GOALS[name] for name in ORDER])
    avg = centroid(np.array([ACT1_WEIGHTS[name] for name in ORDER], float))
    k = int(T["act2"] * SIM_HZ) - 1
    px = np.array([FRAME.stage[2], FRAME.stage[3]])
    off = np.linalg.norm((pos[k] - avg) * px)
    act1 = sum(1 for r in reach_times if r is not None and r < T["act2"])
    print(f"  Act 1: at t={T['act2']:.1f}s the robot is {off:.1f} px from where the pulls cancel out, {act1}/5 goals reached")
    print(f"  Act 1: nearest goal to that point is {min(np.linalg.norm((g - avg) * px, axis=1)):.0f} px away")
    done = [r for r in reach_times if r is not None]
    print(f"  Act 2: {len(done)}/5 goals reached at " + ", ".join(
        f"{n} {r:.2f}s" for n, r in zip(ORDER, reach_times) if r is not None))
    return off, act1, len(done)


# ============================================================ Drawing
P = FRAME.to_px


def centroid(w):
    """Where the pulls cancel out for weights w (the field's sink)."""
    g = np.array([GOALS[name] for name in ORDER])
    return (w[:, None] * g).sum(0) / max(w.sum(), 1e-9)


def text_image(line, size, color, name="inter-medium"):
    """One line of text as a tight RGBA image, plus its width."""
    fnt = text.font(name, size)
    wdt = int(text.width(line, fnt)) + 8
    img = Image.new("RGBA", (wdt, int(size * 1.4)), (0, 0, 0, 0))
    text.draw(img, (4, int(size * 1.08)), line, fnt, pal.rgb255(color))
    return np.array(img)


class Scene:
    def __init__(self, seed: int):
        self.pos, self.weights, self.reach = run_potential_field(seed)
        self.result = report(self.pos, self.weights, self.reach)
        self.goals = {name: P(*xy) for name, xy in GOALS.items()}
        self.goal_px = np.array(list(self.goals.values()))
        self.particles = self._particles(seed)
        self.base = FRAME.base()
        self.map, self.labels = self._map()
        self.counter = {(n, c): text_image(f"{n}/5", 56, c)
                        for n in range(6) for c in (pal.MUTED, pal.RISK, pal.ANSWER)}
        self.closing = text_image(CLOSING, 46, pal.TEXT)
        self.sting = logo.Sting(FRAME, start=T["sting"])

    # ---------------------------------------------------------- drawn once
    def _map(self):
        """Faint dot grid and muted goal rings (additive), and the goal labels (RGBA)."""
        s, c = render.layer(FRAME.width, FRAME.height)
        x0, y0, w, h = FRAME.stage
        mr, mg, mb = pal.rgb(pal.MAP)
        c.set_source_rgba(mr, mg, mb, 0.09)
        for gx in range(27, w, 54):
            for gy in range(27, h, 54):
                c.arc(x0 + gx, y0 + gy, 1.3, 0, 2 * math.pi)
                c.fill()
        c.set_source_rgba(*pal.rgb(pal.MUTED), 0.55)
        c.set_line_width(1.6)
        for px, py in self.goals.values():
            c.arc(px, py, GOAL_R, 0, 2 * math.pi)
            c.stroke()

        labels = Image.new("RGBA", (FRAME.width, FRAME.height), (0, 0, 0, 0))
        fnt = text.font("inter-medium", LABEL_SIZE)
        cx, cy = P(*np.array(list(GOALS.values())).mean(0))
        cap = 0.73 * LABEL_SIZE                      # Inter cap height
        for name, (px, py) in self.goals.items():
            ux, uy = px - cx, py - cy
            ux, uy = ux / math.hypot(ux, uy), uy / math.hypot(ux, uy)
            gap = GOAL_R + 20
            if abs(ux) > 0.8:                        # side goal: label beside it
                x = px + math.copysign(gap, ux)
                text.draw(labels, (x, py + cap / 2), name, fnt, pal.rgb255(pal.TEXT),
                          align="left" if ux > 0 else "right")
            elif uy < 0:                             # top goal: label above
                text.draw(labels, (px, py - gap), name, fnt, pal.rgb255(pal.TEXT), align="center")
            else:                                    # bottom goal: label below
                text.draw(labels, (px, py + gap + cap), name, fnt, pal.rgb255(pal.TEXT), align="center")
        return render.to_bgr(s), np.array(labels)

    def _particles(self, seed):
        """Streamline particles that drift along the ACTUAL field direction (towards the
        current sink), recorded once at 48 Hz. Each lives a few seconds, then respawns."""
        rng = random.Random(seed + 3)
        hz, n = 48, int(DURATION * 48) + 1
        pts = np.zeros((n, N_PARTICLES, 2))
        born = np.zeros((n, N_PARTICLES), int)
        life = np.array([rng.uniform(2.0, 3.4) for _ in range(N_PARTICLES)])

        def spawn():
            return rng.uniform(0.02, 0.98), rng.uniform(0.03, 0.97)

        p = np.array([spawn() for _ in range(N_PARTICLES)])
        b = np.array([-int(rng.uniform(0, 1) * life[i] * hz) for i in range(N_PARTICLES)])
        for k in range(n):
            w = self.weights[min(int(k / hz * SIM_HZ), len(self.weights) - 1)]
            sink = centroid(w)
            d = sink - p
            dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
            if w.sum() > 1e-3:
                p = p + FLOW_SPEED / hz * (d / dist) * np.minimum(1, dist / 0.25)
            for i in np.nonzero((k - b > life * hz) | (dist[:, 0] < 0.012))[0]:
                p[i], b[i] = spawn(), k
            pts[k], born[k] = p, b
        self.part_life = life
        x0, y0, w, h = FRAME.stage
        px = np.stack([x0 + pts[..., 0] * w, y0 + (1 - pts[..., 1]) * h], -1)
        return px, born

    # ---------------------------------------------------------- every frame
    def state(self, t):
        k = min(max(int(round(t * SIM_HZ)), 0), len(self.pos) - 1)
        return k, self.pos[k], self.weights[k]

    def render(self, t: float) -> np.ndarray:
        appear = ease_in_out(phase(t, *T["appear"]))
        k, robot, w = self.state(t)
        field_on = min(1.0, w.sum())
        closing = ease_in_out(phase(t, *T["closing"]))

        em, c = render.layer(FRAME.width, FRAME.height)     # glows
        cr_s, cr = render.layer(FRAME.width, FRAME.height)  # stays crisp
        teal, gold, white = pal.rgb(pal.EXPLORE), pal.rgb(pal.ANSWER), pal.rgb(pal.AGENT)

        # 1. the field: fine teal streamlines flowing towards the current sink
        pts, born = self.particles
        pk = min(int(t * 48), len(pts) - 1)
        trail = int(STREAK * 48)
        heads = pts[pk]
        near = np.min(np.hypot(heads[:, None, 0] - self.goal_px[None, :, 0],
                               heads[:, None, 1] - self.goal_px[None, :, 1]), axis=1)
        age = np.clip((pk - born[pk]) / 48 / self.part_life, 0, 1)
        alpha = (0.34 * np.sin(np.pi * age) ** 0.7 * field_on * appear * (1 - 0.45 * closing)
                 * np.clip((near - GOAL_R) / 40, 0, 1)
                 * (1 - 0.9 * closing * (heads[:, 1] > FRAME.height - FRAME.footer - 160)))
        cr.set_line_width(1.1)
        for i in np.nonzero(alpha > 0.01)[0]:
            start = max(born[pk, i], pk - trail, 0)
            if pk - start < 2:
                continue
            seg = pts[start:pk + 1, i]
            grad = cairo.LinearGradient(*seg[0], *seg[-1])
            grad.add_color_stop_rgba(0, *teal, 0)
            grad.add_color_stop_rgba(1, *teal, alpha[i])
            cr.set_source(grad)
            cr.move_to(*seg[0])
            for q in seg[1:]:
                cr.line_to(*q)
            cr.stroke()

        # 2. the pulls: one thin line from the robot to each goal, brighter with its weight
        rx, ry = P(*robot)
        pull = ease_out(phase(t, *T["pull"]))
        for wi, name in zip(w, ORDER):
            if wi < 0.01:
                continue
            gx, gy = self.goals[name]
            d = math.hypot(gx - rx, gy - ry)
            if d < GOAL_R + 2:
                continue
            ex, ey = gx - (gx - rx) * GOAL_R / d, gy - (gy - ry) * GOAL_R / d
            cr.set_source_rgba(*teal, 0.85 * min(wi, 1) * appear)
            cr.set_line_width(1.8)
            cr.move_to(rx, ry)
            cr.line_to(rx + (ex - rx) * pull, ry + (ey - ry) * pull)
            cr.stroke()

        # 3. goals: reached ones fill with gold, glow, and send one soft ripple
        for name, r in zip(ORDER, self.reach):
            if r is None or t < r:
                continue
            gx, gy = self.goals[name]
            f = pop(phase(t, r, r + 0.45))
            c.set_source_rgba(*gold, 0.5)
            c.arc(gx, gy, (GOAL_R - 5) * f, 0, 2 * math.pi)
            c.fill()
            cr.set_source_rgba(*gold, 0.9 * min(1, f))
            cr.set_line_width(1.8)
            cr.arc(gx, gy, GOAL_R, 0, 2 * math.pi)
            cr.stroke()
            rp = phase(t, r, r + 1.1)
            if 0 < rp < 1:
                cr.set_source_rgba(*gold, 0.55 * (1 - ease_out(rp)))
                cr.set_line_width(1.5)
                cr.arc(gx, gy, GOAL_R + 70 * ease_out(rp), 0, 2 * math.pi)
                cr.stroke()

        # 4. the robot: a white glowing dot with a short fading trail
        tail = [P(*q) for q in self.pos[max(k - int(0.5 * SIM_HZ), 0):k + 1:4]]
        if len(tail) > 2:
            grad = cairo.LinearGradient(*tail[0], *tail[-1])
            grad.add_color_stop_rgba(0, *white, 0)
            grad.add_color_stop_rgba(1, *white, 0.5 * appear)
            c.set_source(grad)
            c.set_line_width(3)
            c.move_to(*tail[0])
            for q in tail[1:]:
                c.line_to(*q)
            c.stroke()
        c.set_source_rgba(*white, appear)
        c.arc(rx, ry, 9, 0, 2 * math.pi)
        c.fill()

        emissive = render.to_bgr(em)
        stage = render.add(render.scale(self.map, appear), emissive, render.glow(emissive),
                           render.to_bgr(cr_s))
        out = render.add(self.base, stage)
        render.blend_rgba(out, self.labels, 0, 0, 0.92 * appear)

        # 5. the counter (top right of the stage) and the closing line (bottom)
        n = sum(1 for r in self.reach if r is not None and r <= t)
        color = pal.ANSWER if n == 5 else pal.MUTED
        img = self.counter[(n, color)]
        cx, cy = FRAME.width - FRAME.margin - img.shape[1], FRAME.header + 22
        render.blend_rgba(out, img, cx, cy, appear)
        coral = math.sin(2 * math.pi * phase(t, *T["stuck"])) ** 2 if n == 0 else 0
        render.blend_rgba(out, self.counter[(0, pal.RISK)], cx, cy, coral)
        line_x = (FRAME.width - self.closing.shape[1]) // 2
        line_y = FRAME.height - FRAME.footer - 120
        render.blend_rgba(out, self.closing, line_x, line_y, closing)

        out = self.sting.apply(out, t)
        fade = 1 - ease_in_out(phase(t, *T["fade"]))
        return out if fade >= 1 else render.scale(out, fade)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    scene = Scene(SEED)
    for warning in FRAME.fit_check():
        print("  note:", warning)
    if mode == "keyframes":
        for p in export.stills(scene.render, {"key1_stuck": 3.8, "key2_focus": 7.5,
                                              "key3_result": 11.0, "cover": 3.8}, MEDIA):
            print("  saved", p)
    elif mode == "preview":
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 3.8
        print("  saved", export.stills(scene.render, {"preview": t}, MEDIA)[0])
    elif mode == "video":
        export.video(scene.render, DURATION, FPS, (FRAME.width, FRAME.height),
                     MEDIA / "02-five-goals.mp4", MEDIA / "02-five-goals.gif")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
