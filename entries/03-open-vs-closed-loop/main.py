"""#03 Motivation is open-loop.

Two robots, same start, same goal, same wind. Robot A (open loop) plans one big
push at Day 0 and never looks again. Robot B (closed loop) checks where it is at
the start of every day and takes one small step towards the goal. B arrives.

    python main.py keyframes      # three stills and the cover in media/
    python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
    python main.py preview 6.5    # one frame at t = 6.5 s -> media/preview.png
    SEED=5 python main.py video   # different gusts
"""
import math
import os
import sys
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image

from aim import Frame, export, logo, palette as pal, render, text
from aim.easing import ease_in_out, ease_out, phase, pop

# ============================================================ Things to tweak
SEED = int(os.environ.get("SEED", "1"))   # which gusts you get
DAYS = 30                                # length of the story, in days
DECAY = 5.0                              # A: its push fades with this time constant (days)
STEP = 0.0567                            # B: one step a day, as a fraction of the distance D
CHECK_EVERY = 1                          # B: measures (and re-aims) every this many days
STEP_TIME = 0.3                          # B: a step takes this part of the day
WIND_DOWN = 0.022                        # wind, in D per day, against the climb
WIND_SIDE = 0.013                        # wind, in D per day, to the right
GUSTS = 0.3                              # gusts change the wind by up to about 30%
WIND_ON = True

START, GOAL = (0.40, 0.19), (0.44, 0.88)  # x, y in 0..1 (y up)
SUB = 48                                 # simulation steps per day

FPS = 24
DURATION = 14.4                          # seconds, including the logo sting
MEDIA = Path(__file__).resolve().parent / "media"

FRAME = Frame(number=3,
              title="Motivation is open-loop.",
              subtitle="Feedback control: small corrections beat a big start")
CLOSING = "Don't start bigger. Check more often."

# Look
OFF_PLAN = 0.25                          # A's trail is fully coral this far off its plan (in D)
COMET_DAYS = 2.5                         # length of A's bright comet tail, in days
N_STREAKS = 26                           # wind streaks
LABEL_SIZE = 28                          # "Motivation" and "Habit", px

# Timeline (seconds): Day 0 to Day 30 play from days[0] to days[1], three days per second
T = dict(appear=(0.0, 0.5), days=(0.5, 10.5), launch=0.7, labels=(1.2, 1.7), wave=0.7,
         closing=(10.6, 11.2), sting=12.4, fade=(14.0, 14.4))


# ============================================================ The algorithm: open loop vs closed loop
def wind_at(day, freq, offset):
    """The wind on a given day: a steady push plus gentle gusts. The same for both robots."""
    gust = sum(math.sin(2 * math.pi * f * day + o) for f, o in zip(freq, offset)) / len(freq)
    return np.array([WIND_SIDE, -WIND_DOWN]) * (1 + GUSTS * gust)


def simulate(seed: int, wind_on: bool | None = None):
    """Both robots start at 0 and aim for a goal at distance D = 1 (units of D, y up).

    Robot A, open loop: its push is decided at Day 0 and never changed.
    Robot B, closed loop: it steps every day, and measures where it is every CHECK_EVERY days.
    Every small time step:
      1. the wind blows (same wind, same moment, for both; neither knows it in advance),
      2. A moves with its planned push, u0 * exp(-day / DECAY), straight along the
         line to the goal, plus the wind. u0 is set so that WITHOUT wind A lands
         exactly on the goal on Day 30. A never measures where it is,
      3. at the start of a check day, B measures where it is and aims straight at the goal
         (between checks it keeps its last aim),
      4. every day B takes one small, eased step of length STEP, plus the wind,
      5. when a check finds the goal less than one step away, that step reaches it: arrived.
    """
    wind_on = WIND_ON if wind_on is None else wind_on
    rng = np.random.default_rng(seed)
    freq, offset = rng.uniform(0.15, 0.45, 3), rng.uniform(0, 2 * math.pi, 3)
    goal = GOAL_DIR                                          # unit vector: the goal is at distance 1
    u0 = 1 / (DECAY * (1 - math.exp(-DAYS / DECAY)))        # lands on the goal with no wind
    dt = 1 / SUB
    a, b, drift = np.zeros(2), np.zeros(2), np.zeros(2)
    A, B, push, wind = [a], [b], [1.0], [drift]
    beads, arrive = [], None
    for day in range(DAYS):
        if arrive is None and day % CHECK_EVERY == 0:      # 3. B measures and aims
            to_goal = goal - b
            dist = float(np.linalg.norm(to_goal))
            aim, length = to_goal / dist, min(STEP, dist)
        elif arrive is None:
            length = STEP                                    #    no check today: same aim as before
        if arrive is None:
            beads.append(b.copy())
        for s in range(SUB):
            d0, d1 = day + s * dt, day + (s + 1) * dt
            w = wind_at(d0 + dt / 2, freq, offset) * dt if wind_on else np.zeros(2)   # 1. wind
            a = a + goal * u0 * DECAY * (math.exp(-d0 / DECAY) - math.exp(-d1 / DECAY)) + w  # 2. A
            if arrive is None:                               # 4. B: eased step + wind
                f0, f1 = s * dt / STEP_TIME, (s + 1) * dt / STEP_TIME
                b = b + aim * length * (ease_in_out(f1) - ease_in_out(f0)) + w
                if length < STEP and f1 >= 1:
                    arrive = d1                              # 5. the last step reached the goal
            drift = drift + w
            A.append(a), B.append(b), push.append(math.exp(-d1 / DECAY)), wind.append(drift)
    return dict(A=np.array(A), B=np.array(B), push=np.array(push), wind=np.array(wind),
                beads=np.array(beads), arrive=arrive, u0=u0)


def report(run, still):
    """Print the numbers the entry promises."""
    A, B, days = run["A"], run["B"], np.arange(len(run["A"])) / SUB
    passed = next((d for d, ya, yb in zip(days, A[:, 1], B[:, 1]) if d > 1 and yb > ya), None)
    print(f"  A without wind misses the goal by {np.linalg.norm(still['A'][-1] - GOAL_DIR) * D_PX:.2f} px")
    print(f"  A with wind misses the goal by {np.linalg.norm(A[-1] - GOAL_DIR) * D_PX:.0f} px"
          f" (highest on day {days[np.argmax(A[:, 1])]:.1f})")
    print("  B passes A in height on " + (f"day {passed:.1f}" if passed else "no day"))
    print("  B arrives " + (f"on Day {math.ceil(run['arrive'])} (day {run['arrive']:.2f}),"
                            f" {np.linalg.norm(B[-1] - GOAL_DIR) * D_PX:.0f} px from the centre"
                            if run["arrive"] else "never"))
    first = run["u0"] * DECAY * (1 - math.exp(-1 / DECAY))
    print(f"  effort: A's first day moves it {first:.3f} D ({first / STEP:.1f}x one step of B);"
          f" in total A pushes 1.00 D, B steps {len(run['beads']) * STEP:.2f} D")
    return passed


# ============================================================ Drawing
START_PX, GOAL_PX = np.array(FRAME.to_px(*START)), np.array(FRAME.to_px(*GOAL))
D_PX = float(np.linalg.norm(GOAL_PX - START_PX))
GOAL_DIR = (GOAL_PX - START_PX) * (1, -1) / D_PX       # unit vector to the goal, y up


def to_px(q):
    """Simulation units (D, y up, start at 0) to pixels."""
    q = np.asarray(q)
    return START_PX + D_PX * q * (1, -1)


def text_image(line, size, color, name="inter-medium"):
    """One line of text as a tight RGBA image."""
    fnt = text.font(name, size)
    img = Image.new("RGBA", (int(text.width(line, fnt)) + 8, int(size * 1.4)), (0, 0, 0, 0))
    text.draw(img, (4, int(size * 1.08)), line, fnt, pal.rgb255(color))
    return np.array(img)


def day_image(n, size=38):
    """'Day N' with every digit in a cell of the same width, so the counter never jumps."""
    fnt = text.font("inter-medium", size)
    cell = max(fnt.getlength(d) for d in "0123456789")
    word = text.width("Day ", fnt)
    img = Image.new("RGBA", (int(word + 2 * cell) + 8, int(size * 1.4)), (0, 0, 0, 0))
    text.draw(img, (4, int(size * 1.08)), "Day", fnt, pal.rgb255(pal.MUTED))
    for i, d in enumerate(str(n)):
        text.draw(img, (4 + word + (i + 0.5) * cell, int(size * 1.08)), d, fnt,
                  pal.rgb255(pal.MUTED), align="center")
    return np.array(img)


class Scene:
    def __init__(self, seed: int):
        self.run = simulate(seed)
        self.passed = report(self.run, simulate(seed, wind_on=False))
        self.a_px, self.b_px = to_px(self.run["A"]), to_px(self.run["B"])
        self.beads_px = to_px(self.run["beads"])
        dev = np.abs(self.run["A"][:, 0] * GOAL_DIR[1] - self.run["A"][:, 1] * GOAL_DIR[0])
        off = np.clip(dev / OFF_PLAN, 0, 1)
        self.a_color = [pal.mix(pal.AGENT, pal.RISK, ease_in_out(f)) for f in off]
        arrive = self.run["arrive"] or 1e9
        self.t_arrive = T["days"][0] + arrive / DAYS * (T["days"][1] - T["days"][0])
        rng = np.random.default_rng(seed + 5)
        self.streaks = [(rng.uniform(-0.2, 1.2), rng.uniform(-0.2, 1.2), rng.uniform(140, 280),
                         rng.uniform(0.6, 1.0)) for _ in range(N_STREAKS)]
        self.base = render.add(FRAME.base(), self._grid())
        self.days = [day_image(n) for n in range(DAYS + 1)]
        self.labels = {"A": text_image("Motivation", LABEL_SIZE, pal.MUTED),
                       "B": text_image("Habit", LABEL_SIZE, pal.MUTED)}
        self.label_xy = self._place_labels()
        self.closing = text_image(CLOSING, 44, pal.TEXT)
        self.sting = logo.Sting(FRAME, start=T["sting"])

    def _grid(self):
        """A faint dot grid on the stage, drawn once."""
        s, c = render.layer(FRAME.width, FRAME.height)
        x0, y0, w, h = FRAME.stage
        c.set_source_rgba(*pal.rgb(pal.MAP), 0.08)
        for gx in range(27, w, 54):
            for gy in range(27, h, 54):
                c.arc(x0 + gx, y0 + gy, 1.3, 0, 2 * math.pi)
                c.fill()
        return render.to_bgr(s)

    def _place_labels(self):
        """For every video frame, put each label next to its robot where it touches no path,
        plan line, goal or other label, looking half a second ahead so it moves once and early.
        A label rides with its robot; when it changes spot it cross-fades: no jumps, no flicker."""
        fnt = text.font("inter-medium", LABEL_SIZE)
        size = {"A": (text.width("Motivation", fnt), 0.73 * LABEL_SIZE),
                "B": (text.width("Habit", fnt), 0.73 * LABEL_SIZE)}
        around = [(1, 0), (1, 1), (1, -1), (0, 1), (0, -1), (-1, 0), (-1, 1), (-1, -1)]
        spots = {"A": around, "B": [(-ox, oy) for ox, oy in around]}   # A prefers right, B left
        spots = {key: [(ox, oy, g) for g in (20, 48) for ox, oy in v] for key, v in spots.items()}
        n_spots, n_frames = len(around) * 2, int(DURATION * FPS) + 1
        hold, fade, ahead = 12, 5, 12                        # frames: stay put, cross-fade, look ahead

        def offset(key, rank):                               # glyph box (left, top) from the robot
            lw, lh = size[key]
            ox, oy, gap = spots[key][rank]
            x = gap if ox > 0 else (-gap - lw if ox < 0 else -lw / 2)
            y = -lh / 2 if oy == 0 else (-gap + 2 - lh if oy < 0 else gap - 2)
            return np.array([x, y])

        def inside(q, r):
            return int(np.sum((q[:, 0] > r[0]) & (q[:, 0] < r[2]) & (q[:, 1] > r[1]) & (q[:, 1] < r[3])))

        plan = START_PX + np.linspace(0, 1, 150)[:, None] * (GOAL_PX - START_PX)
        ang = np.linspace(0, 2 * math.pi, 40)
        ring = GOAL_PX + 26 * np.stack([np.cos(ang), np.sin(ang)], 1)
        x0, y0, w, h = FRAME.stage
        ks = [int(round(self.day_at(f / FPS) * SUB)) for f in range(n_frames)]
        out, rects = {}, {}
        for key, path in (("A", self.a_px), ("B", self.b_px)):
            lw, lh = size[key]
            cost = np.zeros((n_frames, n_spots))             # how much each spot overlaps, frame by frame
            for f, k in enumerate(ks):
                towards = self.b_px[k] + np.linspace(0, 90, 15)[:, None] * (GOAL_PX - self.b_px[k]) / max(
                    1.0, float(np.linalg.norm(GOAL_PX - self.b_px[k])))
                pts = np.vstack([self.a_px[:k + 1:2], self.b_px[:k + 1:2], ring,
                                 self.a_px[k][None], self.b_px[k][None]])
                faint = np.vstack([plan, towards])           # the plan and the glance: faint, cost less
                for rank in range(n_spots):
                    x, y = path[k] + offset(key, rank)
                    r = (x - 7, y - 7, x + lw + 7, y + lh + 7)
                    c = inside(pts, r) + 0.3 * inside(faint, r) + 0.3 * rank
                    c += 50 * (r[0] < x0 + 20 or r[2] > x0 + w - 20 or r[1] < y0 + 90 or r[3] > y0 + h - 120)
                    if "A" in rects:                         # keep clear of the other label
                        q = rects["A"][f]
                        c += 50 * (r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                    cost[f, rank] = c
            now, before, since, track, boxes = None, None, -99, [], []
            for f, k in enumerate(ks):
                window = cost[f:f + ahead].mean(0)
                best = int(np.argmin(window))
                if now is None:
                    now = before = best
                elif best != now and f - since >= hold and window[best] + 1.5 < window[now]:
                    before, now, since = now, best, f
                a, b = path[k] + offset(key, now), path[k] + offset(key, before)
                track.append((a, b, ease_in_out((f - since) / fade)))
                boxes.append((a[0] - 7, a[1] - 7, a[0] + lw + 7, a[1] + lh + 7))
            out[key], rects[key] = track, boxes
        return out

    def day_at(self, t):
        return DAYS * phase(t, *T["days"])

    def render(self, t: float) -> np.ndarray:
        appear = ease_in_out(phase(t, *T["appear"]))
        day = self.day_at(t)
        k = int(round(day * SUB))
        closing = ease_in_out(phase(t, *T["closing"]))
        em, c = render.layer(FRAME.width, FRAME.height)     # glows
        cr_s, cr = render.layer(FRAME.width, FRAME.height)  # stays crisp
        teal, gold, white = pal.rgb(pal.EXPLORE), pal.rgb(pal.ANSWER), pal.rgb(pal.AGENT)
        x0, y0, w, h = FRAME.stage

        # wind: long, faint streaks that move with the real wind
        flow = self.run["wind"][k] + np.array([WIND_SIDE, -WIND_DOWN]) * DAYS * max(0, t - T["days"][1]) / 10
        dx, dy = flow * D_PX * (1, -1)
        ux, uy = np.array([WIND_SIDE, WIND_DOWN]) / math.hypot(WIND_SIDE, WIND_DOWN)
        mr, mg, mb = pal.rgb(pal.MAP)
        cr.set_line_width(1.2)
        for sx, sy, length, a in self.streaks:
            px = x0 + ((sx * w + dx) % (1.4 * w)) - 0.2 * w
            py = y0 + ((sy * h + dy) % (1.4 * h)) - 0.2 * h
            edge = min(px - x0, x0 + w - px, py - y0, y0 + h - py) / 120
            alpha = 0.11 * a * appear * min(1, max(0, edge))
            if alpha <= 0.003:
                continue
            g = cairo.LinearGradient(px, py, px + ux * length, py + uy * length)
            g.add_color_stop_rgba(0, mr, mg, mb, 0)
            g.add_color_stop_rgba(0.5, mr, mg, mb, alpha)
            g.add_color_stop_rgba(1, mr, mg, mb, 0)
            cr.set_source(g)
            cr.move_to(px, py)
            cr.line_to(px + ux * length, py + uy * length)
            cr.stroke()

        # A's plan: a faint dashed line from start to goal
        sx, sy = START_PX
        gx, gy = GOAL_PX
        cr.set_source_rgba(*white, 0.22 * appear)
        cr.set_line_width(1.2)
        cr.set_dash([6, 9])
        cr.move_to(sx, sy)
        cr.line_to(gx - (gx - sx) * 24 / D_PX, gy - (gy - sy) * 24 / D_PX)
        cr.stroke()
        cr.set_dash([])

        # the goal: a small gold target, dim until B arrives, then it blooms
        bloom = ease_out(phase(t, self.t_arrive + 0.4, self.t_arrive + 0.9))
        cr.set_source_rgba(*gold, (0.35 + 0.5 * bloom) * appear)
        cr.set_line_width(1.6)
        cr.arc(gx, gy, 19, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgba(*gold, 0.4 * appear * (1 - bloom))
        cr.arc(gx, gy, 6.5, 0, 2 * math.pi)
        cr.fill()
        if bloom > 0:
            c.set_source_rgba(*gold, 1)
            c.arc(gx, gy, 6.5 * pop(phase(t, self.t_arrive + 0.4, self.t_arrive + 0.8)), 0, 2 * math.pi)
            c.fill()

        # robot A: a white-to-coral trail, a comet tail while the push lasts, a launch flash
        push = self.run["push"][k]
        c.set_line_width(2.4)
        for j in range(0, k, 4):
            e = min(j + 4, k)
            c.set_source_rgba(*self.a_color[j], 0.65 * appear)
            c.move_to(*self.a_px[j])
            c.line_to(*self.a_px[e])
            c.stroke()
        tail = int(COMET_DAYS * SUB)
        for j in range(max(0, k - tail), k, 3):
            f = 1 - (k - j) / tail
            c.set_source_rgba(*self.a_color[j], (0.1 + 0.9 * f) * (0.25 + 0.75 * push))
            c.set_line_width(1.5 + 4.5 * f * (0.3 + 0.7 * push))
            c.move_to(*self.a_px[j])
            c.line_to(*self.a_px[min(j + 3, k)])
            c.stroke()
        ax, ay = self.a_px[k]
        c.set_source_rgba(*white, 0.4 * push * appear)
        c.arc(ax, ay, 7 + 12 * push, 0, 2 * math.pi)
        c.fill()
        c.set_source_rgba(*white, appear)
        c.arc(ax, ay, 6.5, 0, 2 * math.pi)
        c.fill()
        flash = phase(t, T["days"][0], T["days"][0] + T["launch"])
        if 0 < flash < 1:                                    # the launch: the one loud moment
            c.set_source_rgba(*white, 0.9 * (1 - flash) ** 1.5)
            c.set_line_width(1 + 4 * (1 - flash))
            c.arc(sx, sy, 12 + 120 * ease_out(flash), 0, 2 * math.pi)
            c.stroke()
            c.set_source_rgba(*white, (1 - flash) ** 2)
            c.arc(sx, sy, 16 * (1 - 0.5 * flash), 0, 2 * math.pi)
            c.fill()

        # robot B: a fine teal thread, one bead per check, a glance at the goal each day
        c.set_source_rgba(*teal, 0.4 * appear)
        c.set_line_width(1)
        c.move_to(*self.b_px[0])
        for q in self.b_px[1:k + 1:2]:
            c.line_to(*q)
        c.stroke()
        wave = phase(t, self.t_arrive, self.t_arrive + T["wave"])
        n_beads = len(self.beads_px)
        for i, (bx, by) in enumerate(self.beads_px):
            d_bead = i
            if day < d_bead or (i == 0 and day == 0):
                continue
            boost = math.exp(-((i / max(n_beads - 1, 1) - (1.2 * wave - 0.1)) / 0.09) ** 2) if 0 < wave < 1 else 0
            r = 4.2 * pop(phase(day, d_bead, d_bead + 0.4)) + 2.5 * boost
            c.set_source_rgba(*pal.mix(pal.EXPLORE, pal.AGENT, 0.5 * boost), 0.95)
            c.arc(bx, by, r, 0, 2 * math.pi)
            c.fill()
        bx, by = self.b_px[k]
        last = math.floor(day / CHECK_EVERY) * CHECK_EVERY
        glance = phase(day, last, last + 0.8)               # a soft pulse: rises, then fades
        if 0 < day < DAYS and day < (self.run["arrive"] or 1e9) and glance < 1:
            c.set_source_rgba(*teal, 0.3 * math.sin(math.pi * glance) ** 2)
            c.set_line_width(1)
            c.move_to(bx, by)
            c.line_to(gx, gy)
            c.stroke()
        c.set_source_rgba(*white, appear)
        c.arc(bx, by, 6.5, 0, 2 * math.pi)
        c.fill()

        emissive = render.to_bgr(em)
        glow = render.glow(emissive)
        loud = max(0.0, 1 - flash) if flash > 0 else 0.0
        if loud > 0 or bloom > 0:   # extra light: the launch, and the goal's bloom
            extra = np.zeros((FRAME.height // 4, FRAME.width // 4, 3), np.uint8)
            if loud > 0:
                v = int(255 * 0.9 * loud ** 2)
                cv2.circle(extra, (int(sx / 4), int(sy / 4)), 12, (v, v, v), -1)
            if bloom > 0:
                b_, g_, r_ = pal.bgr255(pal.ANSWER)
                cv2.circle(extra, (int(gx / 4), int(gy / 4)), 7,
                           (int(b_ * bloom), int(g_ * bloom), int(r_ * bloom)), -1)
            glow = cv2.add(glow, cv2.resize(cv2.GaussianBlur(extra, (0, 0), 9), (FRAME.width, FRAME.height)))
        out = render.add(self.base, emissive, glow, render.to_bgr(cr_s))

        # labels near the robots (smoothed over the last day), the day counter, the closing line
        f = min(int(round(t * FPS)), len(self.label_xy["A"]) - 1)
        shown = 0.9 * ease_in_out(phase(t, *T["labels"]))
        top = int(LABEL_SIZE * 1.08) - 0.73 * LABEL_SIZE      # cap top inside the label image
        for key in ("A", "B"):
            (nx, ny), (bx_, by_), mix = self.label_xy[key][f]  # new spot, old spot, cross-fade
            render.blend_rgba(out, self.labels[key], int(nx - 4), int(ny - top), shown * mix)
            if mix < 1:
                render.blend_rgba(out, self.labels[key], int(bx_ - 4), int(by_ - top), shown * (1 - mix))
        render.blend_rgba(out, self.days[math.ceil(day - 1e-9)], FRAME.margin - 4, FRAME.header + 28, appear)
        render.blend_rgba(out, self.closing, (FRAME.width - self.closing.shape[1]) // 2,
                          FRAME.height - FRAME.footer - 100, closing)

        out = self.sting.apply(out, t)
        fade = 1 - ease_in_out(phase(t, *T["fade"]))
        return out if fade >= 1 else render.scale(out, fade)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    scene = Scene(SEED)
    for warning in FRAME.fit_check():
        print("  note:", warning)
    if mode == "keyframes":
        for p in export.stills(scene.render, {"key1_launch": 2.5, "key2_pass": 6.5,
                                              "key3_result": 12.0, "cover": 12.0}, MEDIA):
            print("  saved", p)
    elif mode == "preview":
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 6.5
        print("  saved", export.stills(scene.render, {"preview": t}, MEDIA)[0])
    elif mode == "video":
        export.video(scene.render, DURATION, FPS, (FRAME.width, FRAME.height),
                     MEDIA / "03-open-vs-closed-loop.mp4", MEDIA / "03-open-vs-closed-loop.gif")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
