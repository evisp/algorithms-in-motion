"""Extra: 992 goals, one heat map.

Cristiano Ronaldo's career goals fly in one by one, then the dots turn into a heat map.
The step from dots to map is kernel density estimation (KDE): put a small smooth hill on
every point and add the hills up.

    python data.py                # once: download the open data, build data/goals.csv
    python main.py keyframes      # stills in media/
    python main.py video          # MP4 (1080x1350) and a short GIF in media/
    python main.py preview 66     # one frame at t = 66 s -> media/preview.png
"""
import math
import multiprocessing as mp
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from aim import Frame, export, logo, palette as pal, render, text
from aim.easing import ease_in_out, ease_out, phase

# ============================================================ Things to tweak
HERE = Path(__file__).resolve().parent
MEDIA, NAME = HERE / "media", "992-goals"
FRAME = Frame(number=0, label="EXTRA", title="992 goals, one heat map.",
              subtitle="Kernel density estimation")
FPS, DURATION = 30, 90.0

WIDTH = 1.8                    # hill width (the KDE "bandwidth"), in metres
NARROW, WIDE = 0.5, 5.0        # what goes wrong on either side of it
HEIGHT = 7.5                   # how tall the highest hill is drawn, in metres
TRIO = (341, 665, 737)             # the three goals that explain the idea (career goal numbers)
UNKNOWN_WEIGHT = 0.42          # goals without a position pass faster

# Goals that get a moment of their own: number -> (headline, detail)
SPOTLIGHT = {287: ("33 metres, the longest on this map", "Osasuna v Real Madrid, 31 March 2012"),
             649: ("The overhead kick", "Juventus v Real Madrid, 3 April 2018"),
             784: ("The men's international record", "His 110th for Portugal, v Ireland, 1 September 2021")}

T = dict(hook=(0.0, 3.5), collapse=(3.3, 4.5), goals=(4.7, 43.0), lines_out=(45.6, 47.0),
         pens_out=(49.2, 50.2), zoom=(52.0, 54.6), hills=(54.8, 57.6, 58.5), every=(62.2, 68.6),
         narrow=(70.4, 72.2), wide=(74.2, 76.4), right=(78.2, 80.0), top=(80.8, 83.4),
         contour=(83.2, 84.6), sting=88.0, fade=(89.6, 90.0))

# Camera keys: time -> (turn, tilt, distance, look-at side, look-at dist), degrees and metres.
# Tilt 90 looks straight down.
CAMERA = [(0.0, -24, 34, 58, 0, 11), (4.5, 8, 40, 60, 0, 13), (24.0, -7, 40, 59, 0, 13),
          (43.0, 6, 42, 60, 0, 13), (45.4, 6, 42, 60, 0, 13), (48.0, 0, 90, 62, 0, 11.0),
          (52.0, 0, 90, 62, 0, 11.0), (54.6, -20, 32, 27, None, None), (61.8, 6, 34, 27, None, None),
          (67.5, 22, 36, 57, 0, 11), (74.0, 4, 36, 57, 0, 11), (80.6, -20, 37, 57, 0, 11),
          (83.4, 0, 90, 54, 0, 9.5), (90.0, 0, 90, 54, 0, 9.5)]

PITCH = "#10161D"
RAMP = [(0.00, PITCH), (0.10, "#0E3339"), (0.32, "#17807B"), (0.58, pal.EXPLORE),
        (0.80, pal.ANSWER), (1.00, "#FFF0BF")]


# ============================================================ The algorithm
def kde(points, weights, width, side, dist):
    """Kernel density estimation on a grid.

    points: (n, 2) positions in metres; weights: one number per point, usually 1;
    width: the hill width; side, dist: the grid's coordinates along each axis.
    Returns goals per square metre, as an array of shape (len(side), len(dist)).
    """
    # 1. Give every point a hill: a Gaussian bump centred on it. A round 2D bump is
    #    the product of two 1D bumps, one along each axis.
    hill_side = np.exp(-0.5 * ((side[:, None] - points[:, 0]) / width) ** 2)
    hill_dist = np.exp(-0.5 * ((dist[:, None] - points[:, 1]) / width) ** 2)

    # 2. Add the hills up, at every grid cell.
    total = (hill_side * weights) @ hill_dist.T

    # 3. Scale each hill so that it holds exactly one goal, whatever its width.
    return total / (2 * math.pi * width ** 2)


def half_region(points, width, side, dist):
    """The density level whose region holds half of the points, and that region's area."""
    density = kde(points, np.ones(len(points)), width, side, dist)
    at_points = np.array([kde(points, np.ones(len(points)), width, p[:1], p[1:])[0, 0] for p in points])
    level = np.median(at_points)
    return level, (density >= level).sum() * (side[1] - side[0]) * (dist[1] - dist[0])


# ============================================================ Camera
def camera(t, focus):
    """The camera's five numbers at time t, eased between keys."""
    keys = [(k[0], *(f if v is None else v for v, f in zip(k[1:], (0, 0, 0, *focus)))) for k in CAMERA]
    for a, b in zip(keys[:-1], keys[1:]):
        if t <= b[0]:
            f = ease_in_out(phase(t, a[0], b[0]))
            return [x + (y - x) * f for x, y in zip(a[1:], b[1:])]
    return keys[-1][1:]


class View:
    """Projects metres (side, dist, height) to pixels. Attacking goes up the screen."""
    CX, CY, F = 540, 640, 1500

    def __init__(self, turn, tilt, away, side, dist):
        a, e = math.radians(turn), math.radians(tilt)
        self.right = np.array([math.cos(a), math.sin(a), 0])
        self.fwd = np.array([-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e)])
        self.up = np.array([-math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e)])
        self.eye = np.array([side, -dist, 0]) - self.fwd * away

    def __call__(self, side, dist, height=0.0):
        p = np.stack(np.broadcast_arrays(side, -np.asarray(dist, float), height), -1) - self.eye
        z = np.maximum(p @ self.fwd, 0.5)
        return np.stack([self.CX + self.F * (p @ self.right) / z, self.CY - self.F * (p @ self.up) / z], -1)

    def scale(self, side, dist):
        """Pixels per metre at a point on the ground."""
        return self.F / max(float((np.array([side, -dist, 0]) - self.eye) @ self.fwd), 0.5)


# ============================================================ Pitch
def pitch_lines():
    """Pitch markings as polylines in metres."""
    seg = lambda x0, d0, x1, d1: np.linspace((x0, d0), (x1, d1), max(2, int(math.dist((x0, d0), (x1, d1)) / 0.4)))
    out = [seg(-34, 0, 34, 0), seg(-34, 0, -34, 52), seg(34, 0, 34, 52)]
    for half, depth in ((20.16, 16.5), (9.16, 5.5)):
        out += [seg(-half, 0, -half, depth), seg(-half, depth, half, depth), seg(half, depth, half, 0)]
    a = math.acos(5.5 / 9.15)
    arc = np.linspace(-a, a, 40)
    return out + [np.stack([9.15 * np.sin(arc), 11 + 9.15 * np.cos(arc)], 1)]


def colors(v):
    """Density 0..1 -> BGR, through the ramp."""
    stops = [s for s, _ in RAMP]
    bgr = np.array([pal.bgr255(c) for _, c in RAMP], float)
    return np.stack([np.interp(v, stops, bgr[:, k]) for k in range(3)], -1)


# ============================================================ Text
@lru_cache(maxsize=4096)
def sprite(line, size, color=pal.TEXT, font="inter-medium"):
    f = text.font(font, size)
    img = Image.new("RGBA", (int(text.width(line, f)) + 8, int(size * 1.4)), pal.rgb255(color) + (0,))
    text.draw(img, (4, size * 1.05), line, f, pal.rgb255(color))
    return np.array(img)


def put(img, xy, line, size, color=pal.TEXT, font="inter-medium", align="left", alpha=1.0):
    s = sprite(line, size, color, font)
    dx = {"left": 4, "center": s.shape[1] / 2, "right": s.shape[1] - 4}[align]
    render.blend_rgba(img, s, int(round(xy[0] - dx)), int(round(xy[1] - size * 1.05)), alpha)


def window(t, start, end, soft=0.4):
    """0 -> 1 -> 0: visible between start and end, with soft edges."""
    return ease_in_out(phase(t, start, start + soft)) * (1 - ease_in_out(phase(t, end - soft, end)))


# ============================================================ The scene
class Scene:
    def __init__(self):
        path = HERE / "data" / "goals.csv"
        if not path.exists():
            sys.exit("data/goals.csv is missing: run  python data.py  first")
        g = self.g = pd.read_csv(path)
        self.year = pd.to_datetime(g.date).dt.year.values
        self.pos = g[["side", "dist"]].values
        self.end = g[["mouth_x", "mouth_z"]].values
        self.known, self.lined = g.dist.notna().values, g.mouth_x.notna().values
        self.pen = (g.kind == "penalty").values
        self.start = self._schedule()

        self.use = np.flatnonzero(self.known & ~self.pen)         # what the heat map is made of
        self.pts = self.pos[self.use]
        self.trio = [int(np.flatnonzero(self.use == n - 1)[0]) for n in TRIO]
        self.focus = self.pts[self.trio].mean(0)
        # the whole pitch, the same but finer for the pull-back, and the trio's surroundings
        self.grid = np.arange(-24.84, 25, 0.27), np.arange(-3.24, 37.9, 0.27)
        self.fine = np.arange(-24.84, 25, 0.18), np.arange(-3.24, 37.9, 0.18)
        a, b = np.round(self.focus / 1.08) * 1.08
        self.close = np.arange(a - 9.72, a + 9.8, 0.18), np.arange(b - 9.72, b + 9.8, 0.18)
        self.ones = np.ones(len(self.use))
        self.full = kde(self.pts, self.ones, WIDTH, *self.grid)
        self.level, self.area = half_region(self.pts, WIDTH, np.arange(-34, 34, .2), np.arange(0, 45, .2))
        far = np.hypot(*(self.pts - self.focus).T)
        self.order = (far / far.max()) ** 0.7

        self.lines = pitch_lines()
        self.base = FRAME.base()
        self.sting = logo.Sting(FRAME, start=T["sting"])
        x0, y0, w, h = FRAME.stage
        fade = np.clip(np.minimum(np.arange(h) / 90, (h - 1 - np.arange(h)) / 110), 0, 1)
        self.edge = np.zeros((FRAME.height, 1, 1), np.float32)
        self.edge[y0:y0 + h, 0, 0] = fade * fade * (3 - 2 * fade)

    def _schedule(self):
        """When each goal is scored in the video: steady pace, with pauses for the spotlights."""
        w = np.where(self.known, 1.0, UNKNOWN_WEIGHT)
        t0, t1 = T["goals"]
        pause = 2.3
        w = w / w.sum() * (t1 - t0 - pause * len(SPOTLIGHT))
        start, t = np.zeros(len(w)), t0
        for i in range(len(w)):
            start[i] = t
            t += w[i] + (pause if i + 1 in SPOTLIGHT else 0)
        return start

    # -------------------------------------------------------- what the hills look like at time t
    def hills(self, t):
        """(density scaled to 0..1, height factor, grid) or None when the pitch is flat."""
        if t < T["collapse"][1]:
            return self.full / self.full.max(), (1 - ease_in_out(phase(t, *T["collapse"]))), self.grid
        if t < T["hills"][0]:
            return None
        one = 1 / (2 * math.pi * WIDTH ** 2)
        width = WIDTH
        for name, goal in (("narrow", NARROW), ("wide", WIDE), ("right", WIDTH)):
            width *= (goal / width) ** ease_in_out(phase(t, *T[name]))
        if t < T["every"][1]:
            a, b = T["every"]
            weights = ease_out_array((t - a - self.order * (b - a - 1.0)) / 1.0)
            for k, i in enumerate(self.trio):
                weights[i] = ease_out(phase(t, T["hills"][k], T["hills"][k] + 1.1))
            grid = self.close if t < a else self.fine
            d = kde(self.pts, weights, WIDTH, *grid)
            return d / max(d.max(), one / 0.52), 0.55 + 0.45 * ease_in_out(phase(t, a, b)), grid
        d = self.full if width == WIDTH else kde(self.pts, self.ones, width, *self.grid)
        return d / d.max(), 1 - ease_in_out(phase(t, *T["top"])), self.grid

    # -------------------------------------------------------- drawing
    def draw_pitch(self, view):
        s, c = render.layer(FRAME.width, FRAME.height)
        mr = pal.rgb(pal.MAP)
        c.set_source_rgb(*pal.rgb(PITCH))
        self._poly(c, view([-60, 60, 60, -60], [0, 0, 52, 52]))
        c.fill()
        for k in range(0, 10, 2):                                    # mown stripes
            c.set_source_rgba(*mr, 0.035)
            self._poly(c, view([-60, 60, 60, -60], [k * 5.5, k * 5.5, k * 5.5 + 5.5, k * 5.5 + 5.5]))
            c.fill()
        ground = cv2.add(self.base, (render.to_bgr(s) * 0.85 * self.edge).astype(np.uint8))
        s, c = render.layer(FRAME.width, FRAME.height)
        c.set_source_rgba(*mr, 0.36)
        c.set_line_width(1.8)
        for line in self.lines:
            self._poly(c, view(line[:, 0], line[:, 1]), close=False)
            c.stroke()
        x, y = view(0, 11.0)
        c.arc(x, y, 2.5, 0, 7)
        c.fill()
        return cv2.add(ground, (render.to_bgr(s) * self.edge).astype(np.uint8))

    def draw_goal(self, c, view, alpha):
        """Posts, crossbar and a net, in 3D."""
        if alpha <= 0:
            return
        w, h, back = 3.66, 2.44, -1.9
        c.set_line_width(0.8)
        c.set_source_rgba(*pal.rgb(pal.MAP), 0.30 * alpha)
        for x in np.linspace(-w, w, 15):
            self._poly(c, view([x, x, x], [0, back * 0.55, back], [h, h, 0]), close=False)
        for f in np.linspace(0, 1, 6):
            self._poly(c, view([-w, w], [back * (0.55 + 0.45 * f)] * 2, [h * (1 - f)] * 2), close=False)
        c.stroke()
        c.set_source_rgba(*pal.rgb(pal.AGENT), 0.95 * alpha)
        c.set_line_width(3.6)
        self._poly(c, view([-w, -w, w, w], [0, 0, 0, 0], [0, h, h, 0]), close=False)
        c.stroke()

    @staticmethod
    def _poly(c, pts, close=True):
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        if close:
            c.close_path()

    def draw_hills(self, img, view, v, lift, grid):
        """The density as a landscape, painted from the goal line towards the viewer."""
        SS = 2                                                       # supersampling, for clean edges
        x0, y0, w, h = FRAME.stage
        big = np.zeros((h * SS, w * SS, 4), np.uint8)                # colour times opacity, and opacity
        z = v * HEIGHT * lift
        side, dist = grid
        S, D = np.meshgrid(side, dist, indexing="ij")
        flat = view(S, D, z)
        p = np.round((flat - (x0, y0)) * SS * 16).astype(np.int32)
        gx, gy = np.gradient(z, side, dist)
        light = (0.42 * -gx - 0.25 * gy + 0.87) / np.sqrt(gx ** 2 + gy ** 2 + 1)
        shade = 1 + lift * (np.clip(0.62 + 0.44 * light, 0.45, 1.12) - 1)
        col = colors(v) * shade[..., None]
        rows = np.clip(np.round(flat[..., 1]).astype(int), 0, y0 + h - 1)
        solid = np.clip(v / 0.16, 0, 1)[..., None]                  # low hills are see-through
        solid = solid * solid * (3 - 2 * solid) * self.edge[rows, 0]
        quad = np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], 2)
        ridge = np.concatenate([np.clip(col * 1.35 + 14, 0, 255) * solid, solid * 255], 2)
        col = np.concatenate([col * solid, solid * 255], 2)
        qc = (col[:-1, :-1] + col[1:, 1:]) / 2
        show = (v[:-1, :-1] + v[1:, 1:]) / 2 > 0.004

        # pitch markings lie on top of the hills
        every = round(1.08 / (dist[1] - dist[0]))                    # a ridge line every 1.08 m
        marks = [[] for _ in dist]
        for line in self.lines:
            i = np.interp(line[:, 0], side, np.arange(len(side)))
            j = np.interp(line[:, 1], dist, np.arange(len(dist)))
            lv = v[np.round(i).astype(int), np.round(j).astype(int)]
            q = np.round((view(line[:, 0], line[:, 1], lv * HEIGHT * lift + 0.03) - (x0, y0)) * SS * 16).astype(np.int32)
            for k in range(len(line) - 1):
                if lv[k] > 0.004 and side[0] < line[k, 0] < side[-1] and dist[0] < line[k, 1] < dist[-1]:
                    marks[min(int(max(j[k], j[k + 1])), len(dist) - 2)].append((q[k], q[k + 1], col[int(round(i[k])), int(round(j[k]))]))
        flat_map = lift < 0.35                                       # nearly flat: smooth the cells away
        for j in range(len(dist) - 1):
            for i in np.flatnonzero(show[:, j]):
                cv2.fillConvexPoly(big, quad[i, j], qc[i, j].tolist(), cv2.LINE_8, 4)
            if j % every == 0 and lift > 0.02:
                for i in np.flatnonzero(show[:, j]):
                    a = min(1.0, v[i, j] * 5) * min(1, lift * 2)
                    color = qc[i, j] * (1 - a) + ridge[i, j] * a
                    cv2.line(big, p[i, j], p[i + 1, j], color.tolist(), SS, cv2.LINE_AA, 4)
            if not flat_map:
                self._marks(big, marks[j], SS)
        if flat_map:
            big = cv2.GaussianBlur(big, (0, 0), 0.5 + 11 * (1 - lift / 0.35))
            for row in marks:
                self._marks(big, row, SS)
        out = img.copy()
        big = cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
        stage = out[y0:y0 + h, x0:x0 + w]
        stage[:] = np.clip(stage * (1 - big[..., 3:] / 255) + big[..., :3], 0, 255).astype(np.uint8)
        return out

    @staticmethod
    def _marks(big, row, SS):
        for a, b, base in row:
            line = base[:3] * 0.85 + np.array(pal.bgr255(pal.MAP)) * 0.34 * base[3] / 255
            cv2.line(big, a, b, np.append(line, base[3]).tolist(), SS + 1, cv2.LINE_AA, 4)

    def arc(self, i, view, u0=0.0, u1=1.0, n=14):
        """The ball's flight for goal i, between fractions u0 and u1."""
        u = np.linspace(u0, u1, n)
        (s, d), (mx, mz) = self.pos[i], self.end[i]
        rise = 0.35 + 0.055 * math.hypot(s - mx, d)
        return view(s + (mx - s) * u, d * (1 - u), mz * u + 4 * rise * u * (1 - u))

    def draw_goals(self, c, view, t, hills):
        """Lines, dots and balls in the air."""
        lines = 1 - ease_in_out(phase(t, *T["lines_out"]))
        dots = 1 - ease_in_out(phase(t, T["every"][0], T["every"][0] + 3.0))
        pens = 1 - ease_in_out(phase(t, *T["pens_out"]))
        near = ease_in_out(phase(t, *T["zoom"]))                     # zoomed in: only the trio stays bright
        teal, white = pal.rgb(pal.EXPLORE), pal.rgb(pal.AGENT)
        height = np.zeros(len(self.pos))                             # dots ride up on their hills
        if hills is not None:
            v, lift, (side, dist) = hills
            i, j = np.searchsorted(side, self.pts[:, 0]), np.searchsorted(dist, self.pts[:, 1])
            ok = (i < len(side)) & (j < len(dist))
            height[self.use[ok]] = v[i[ok], j[ok]] * HEIGHT * lift
        trio = {int(self.use[i]) for i in self.trio}
        spot = next((n - 1 for n in SPOTLIGHT if self.start[n - 1] <= t < self.start[n - 1] + 2.5), None)
        calm = 1 - 0.65 * window(t, self.start[spot], self.start[spot] + 2.5) if spot is not None else 1.0
        for i in np.flatnonzero(self.known):
            age = t - self.start[i]
            if age < 0:
                break
            slow = (i + 1) in SPOTLIGHT
            fly = 1.0 if slow else 0.6
            u = ease_in_out(min(age / fly, 1)) if self.lined[i] else 1
            fresh = max(0.0, 1 - (age - fly) / (1.3 if slow else 0.5)) if u >= 1 else 1.0
            if self.lined[i] and lines > 0:
                if u >= 1:
                    a = (0.03 if self.pen[i] else 0.13) * calm * lines
                    c.set_source_rgba(*teal, a)
                    c.set_line_width(1.3)
                    self._poly(c, self.arc(i, view), close=False)
                    c.stroke()
                if fresh > 0:
                    head = min(u, 1)
                    tail = 0 if slow else max(0, head - 0.55)
                    c.set_source_rgba(*(white if slow else teal), 0.9 * fresh)
                    c.set_line_width(4.2 if slow else 2.4)
                    self._poly(c, self.arc(i, view, tail, head, 24), close=False)
                    c.stroke()
                x, y = self.arc(i, view, u, u, 1)[0]
                c.set_source_rgba(*white, (1 if u < 1 else 0.35 + 0.65 * fresh) * lines * (calm if u >= 1 and not slow else 1))
                c.arc(x, y, (6.5 if slow else 4.2) if u < 1 else 1.6 + 5 * fresh, 0, 7)
                c.fill()
            if not self.pen[i] and dots > 0:
                k = min(view.scale(*self.pos[i]) / 24, 1.9)
                mine = i in trio
                a = 0.9 * calm * (1 if mine else 1 - 0.78 * near) * dots
                hot = max(0.0, 1 - age / 0.5)
                x, y = view(*self.pos[i], height[i])
                a *= 1 - near * (1 - phase(y, 270, 360))
                c.set_source_rgba(*(p + (w - p) * hot for p, w in zip(teal, white)), max(a, hot))
                c.arc(x, y, (3.1 + 4 * hot + (1.2 * near if mine else 0)) * k, 0, 7)
                c.fill()
        count = int((self.pen & (self.start <= t)).sum())
        if count and pens > 0 and t < T["pens_out"][1]:
            x, y = view(0, 11.0)
            c.set_source_rgba(*teal, 0.9 * calm * pens)
            c.arc(x, y, 5 + 9 * math.sqrt(count / 186), 0, 7)
            c.fill()
        return count, pens

    def draw_years(self, img, t, alpha):
        """Goals per year: all of them in grey, those with a known position in teal."""
        if alpha <= 0:
            return
        scored = self.start <= t
        x0, w, y1, tall = FRAME.margin, (FRAME.width - 2 * FRAME.margin) / 25, 1112, 78
        over = img.copy()
        now = self.year[scored].max() if scored.any() else 2002
        for k in range(25):
            of = self.year == 2002 + k
            xa, xb = int(x0 + k * w + 3), int(x0 + (k + 1) * w - 3)
            for mask, color in ((of & scored, "#46505E"), (of & scored & self.known, pal.EXPLORE)):
                h = mask.sum() / 69 * tall
                if h > 0:
                    cv2.rectangle(over, (xa, int(y1 - h)), (xb, y1), pal.bgr255(color), -1)
            cv2.line(over, (xa, y1 + 3), (xb, y1 + 3), pal.bgr255("#2A323D"), 1)
        cv2.addWeighted(over, alpha, img, 1 - alpha, 0, dst=img)
        for y in {2002, 2010, 2018, 2026}:
            if abs(y - now) > 1:
                put(img, (x0 + (y - 2002 + .5) * w, y1 + 30), str(y), 20, pal.MUTED, "inter", "center", alpha * .75)
        put(img, (x0 + (now - 2002 + .5) * w, y1 + 31), str(now), 23, pal.TEXT, align="center", alpha=alpha)

    def captions(self, img, t, count, pens, view):
        m, r = FRAME.margin, FRAME.width - FRAME.margin
        say = lambda a, b, big, small="": (put(img, (m, 196), big, 42, alpha=window(t, a, b)),
                                           small and put(img, (m, 242), small, 27, pal.MUTED, "inter", alpha=window(t, a, b)))
        a = 1 - ease_in_out(phase(t, 3.1, 3.7))
        put(img, (m, 212), "992 goals.", 64, alpha=a)
        put(img, (m, 266), "Where do they come from?", 34, pal.MUTED, "inter", alpha=a)

        # counters and years
        hud = window(t, 4.3, 45.9, 0.5)
        scored = self.start <= t
        if hud > 0:
            put(img, (m - 4, 226), str(int(scored.sum())), 92, alpha=hud)
            put(img, (m, 262), "career goals", 25, pal.MUTED, "inter", alpha=hud)
            put(img, (r, 226), str(int((scored & self.known).sum())), 92, pal.EXPLORE, align="right", alpha=hud)
            put(img, (r, 262), "with a known position", 25, pal.MUTED, "inter", "right", hud)
            self.draw_years(img, t, hud)
        note = window(t, 5.0, 10.2)
        put(img, (540, 318), "Few shot positions are public before 2011,", 27, alpha=note, align="center")
        put(img, (540, 352), "so at first only the counter moves.", 27, alpha=note, align="center")
        for n, (head, detail) in SPOTLIGHT.items():
            a = window(t, self.start[n - 1] + 0.1, self.start[n - 1] + 2.5, 0.3)
            put(img, (540, 322), head, 34, align="center", alpha=a)
            put(img, (540, 358), detail, 25, pal.MUTED, "inter", "center", a)
        if count and pens > 0 and 12 < t < T["pens_out"][1]:
            x, y = view(0, 11.0)
            quiet = 0 if any(self.start[n - 1] - .2 <= t < self.start[n - 1] + 2.5 for n in SPOTLIGHT) else 1
            a, line = pens * quiet * phase(t, 12, 12.6), f"{count} penalties"
            wide = sprite(line, 22).shape[1]
            box = np.full((34, wide + 12, 4), (9, 11, 15, 205), np.uint8)
            render.blend_rgba(img, box, int(x + 20), int(y - 17), a)
            put(img, (x + 30, y + 8), line, 22, alpha=a)

        n = len(self.use)
        say(46.0, 49.0, f"{n + 149} dots.", "So many overlap that the pattern is hard to read.")
        say(49.1, 52.4, "Set the penalties aside.", "They all share one spot and would hide the rest.")
        say(54.4, 57.4, "Give a goal a small hill.", "Highest at the dot, fading out around it.")
        say(57.5, 62.0, "Where hills overlap, they add up.", "That is the whole idea.")
        say(62.2, 70.0, f"Now do it for all {n}.", "Kernel density estimation: one hill per point.")
        say(70.3, 74.2, "Hills too narrow?", "You only see single goals.")
        say(74.3, 78.2, "Hills too wide?", "Everything melts into one blob.")
        say(78.3, 81.8, "In between, the pattern appears.")
        frac = 40.32 * 16.5 / self.area
        assert 5.5 < frac < 6.5, "update the closing caption"
        say(83.2, 88.4, "Half of them come from inside this line.", "An area one sixth the size of the penalty box.")

        slider = window(t, 70.2, 81.2, 0.5)                          # the hill-width slider
        if slider > 0:
            width = WIDTH
            for name, goal in (("narrow", NARROW), ("wide", WIDE), ("right", WIDTH)):
                width *= (goal / width) ** ease_in_out(phase(t, *T[name]))
            xa, xb, y = 300, 780, 1090
            f = math.log(width / NARROW) / math.log(WIDE / NARROW)
            over = img.copy()
            cv2.line(over, (xa, y), (xb, y), pal.bgr255("#46505E"), 4, cv2.LINE_AA)
            cv2.circle(over, (int(xa + f * (xb - xa)), y), 13, pal.bgr255(pal.TEXT), -1, cv2.LINE_AA)
            cv2.addWeighted(over, slider, img, 1 - slider, 0, dst=img)
            put(img, (540, y - 32), f"hill width {width:.1f} m", 27, align="center", alpha=slider)
            put(img, (xa - 26, y + 9), "narrow", 24, pal.MUTED, "inter", "right", slider)
            put(img, (xb + 26, y + 9), "wide", 24, pal.MUTED, "inter", "left", slider)
        src = window(t, 83.6, 88.4, 0.5)
        put(img, (m, 1100), f"{n} non-penalty goals with a known position, mostly 2011 to 2026", 21, pal.MUTED, "inter", alpha=src)
        put(img, (m, 1130), "Shot data: Opta (via pannadata), StatsBomb, Understat", 21, pal.MUTED, "inter", alpha=src)

    def draw_contour(self, c, view, t):
        f = ease_in_out(phase(t, *T["contour"]))
        if f <= 0:
            return
        fine = cv2.resize((self.full / self.level * 100).astype(np.float32), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        edges, _ = cv2.findContours((fine >= 100).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c.set_source_rgb(*pal.rgb(pal.AGENT))
        c.set_line_width(4)
        for e in edges:
            e = e[:, 0, :].astype(float)
            k = np.ones(9) / 9
            ring = np.stack([np.convolve(np.r_[e[-4:, a], e[:, a], e[:4, a]], k, "valid") for a in (0, 1)], 1)
            side, dist = self.grid
            step = side[1] - side[0]
            q = view(side[0] + (ring[:, 1] / 4 - .375) * step, dist[0] + (ring[:, 0] / 4 - .375) * step)
            self._poly(c, q[:max(2, int(f * len(q)))], close=f >= 1)
            c.stroke()

    def render(self, t):
        view = View(*camera(t, self.focus))
        img = self.draw_pitch(view)
        hills = self.hills(t)
        away = ease_in_out(phase(t, *T["zoom"])) * (1 - ease_in_out(phase(t, T["every"][0] + 1, T["every"][1])))
        em, c = render.layer(FRAME.width, FRAME.height)
        self.draw_goal(c, view, 1 - away)
        goal = (render.to_bgr(em) * self.edge).astype(np.uint8)
        img = render.add(img, goal, render.scale(render.glow(goal), 0.6))
        light = np.zeros_like(img)
        if hills is not None and hills[0].max() > 0 and hills[1] + (t > T["hills"][0]) > 0:
            v, lift, grid = hills
            before = img
            img = self.draw_hills(img, view, v * (1 if t > T["hills"][0] else min(1, lift * 1.6)), lift, grid)
            light = cv2.subtract(img, before)
        em, c = render.layer(FRAME.width, FRAME.height)
        count, pens = 0, 0
        if T["goals"][0] <= t < T["every"][0] + 3.0:
            count, pens = self.draw_goals(c, view, t, hills)
        emissive = (render.to_bgr(em) * self.edge).astype(np.uint8)
        img = render.add(img, emissive, render.scale(render.glow(emissive), 0.75), render.glow(light, 3, 14, 0.06, 0.16))
        x0, y0, w, h = FRAME.stage                                   # header and footer stay crisp
        img[:y0], img[y0 + h:] = self.base[:y0], self.base[y0 + h:]
        if t > T["contour"][0]:
            s, c = render.layer(FRAME.width, FRAME.height)
            self.draw_contour(c, view, t)
            img = cv2.max(img, render.to_bgr(s))
        self.captions(img, t, count, pens, view)
        img = self.sting.apply(img, t)
        fade = 1 - ease_in_out(phase(t, *T["fade"]))
        return img if fade >= 1 else render.scale(img, fade)


def ease_out_array(u):
    return 1 - (1 - np.clip(u, 0, 1)) ** 3


# ============================================================ Commands
_scene = None


def _frame(t):
    """One frame, in a worker process (each worker builds its own scene once)."""
    global _scene
    cv2.setNumThreads(1)
    _scene = _scene or Scene()
    return _scene.render(t)


def make_video():
    MEDIA.mkdir(exist_ok=True)
    times = [k / FPS for k in range(int(round(DURATION * FPS)))]
    with mp.Pool() as pool:
        frames = pool.imap(_frame, times, chunksize=6)
        export.video(lambda t: next(frames), DURATION, FPS, (FRAME.width, FRAME.height), MEDIA / f"{NAME}.mp4")
    # the GIF is a short cut for the README: the hills rising, then the width changing
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "62", "-t", "22.5", "-i", str(MEDIA / f"{NAME}.mp4"),
                    "-vf", "setpts=PTS/2,fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];"
                    "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", "-loop", "0",
                    str(MEDIA / f"{NAME}.gif")], check=True)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    if mode == "video":
        return make_video()
    scene = Scene()
    print(f"  half of {len(scene.use)} goals within {scene.area:.0f} square metres")
    if mode == "keyframes":
        export.stills(scene.render, {"key1_goals": 44.5, "key2_hills": 61.0, "key3_map": 86.5, "cover": 2.2}, MEDIA)
    elif mode == "preview":
        export.stills(scene.render, {"preview": float(sys.argv[2]) if len(sys.argv) > 2 else 66.0}, MEDIA)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
