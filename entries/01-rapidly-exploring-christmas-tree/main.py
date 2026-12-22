"""#01 Rapidly-exploring Christmas Tree.

A Rapidly-exploring Random Tree (RRT) grows on an occupancy map whose free space
has the shape of a Christmas tree. Ornaments are obstacles wrapped in layered
safety zones that the planner may not enter. The best branch becomes a gold
path, a robot follows it, and the star lights up when it arrives.

    python main.py keyframes      # three stills in media/
    python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
    python main.py preview 7.4    # one frame at t = 7.4 s -> media/preview.png
    SEED=5 python main.py video   # a different random tree
"""
import math
import os
import random
import sys
from pathlib import Path

import cv2
import numpy as np

from aim import Frame, export, logo, palette as pal, render, text
from aim.easing import ease_in_out, ease_out, phase

# ============================================================ Things to tweak
SEED = int(os.environ.get("SEED", "1"))   # which random tree you get
N_NODES = 950                            # how many nodes the tree grows
STEP = 0.021                             # branch length (map is 1 x 1)
GOAL_BIAS = 0.04                         # how often the planner samples the goal itself

FPS = 24
DURATION = 13.0                          # seconds, including the logo sting
MEDIA = Path(__file__).resolve().parent / "media"

FRAME = Frame(number=1,
              title="A robot grew this tree.",
              subtitle="Rapidly-exploring random tree with safety zones")

# The map: free space is three stacked triangles plus a trunk (x, y in 0..1, y up)
TIERS = [((0.50, 0.555), (0.175, 0.245), (0.825, 0.245)),
         ((0.50, 0.725), (0.245, 0.445), (0.755, 0.445)),
         ((0.50, 0.885), (0.315, 0.620), (0.685, 0.620))]
TRUNK = (0.458, 0.150, 0.542, 0.250)      # x0, y0, x1, y1
START, GOAL, STAR = (0.50, 0.170), (0.50, 0.855), (0.50, 0.905)

# Ornaments are obstacles. Each sits inside layered safety zones (risk levels);
# the outermost ring is the margin the planner may not cross.
ORNAMENTS = [(0.505, 0.335), (0.315, 0.300), (0.685, 0.300), (0.575, 0.470),
             (0.420, 0.520), (0.540, 0.635), (0.430, 0.715), (0.555, 0.775)]
CORE_R = 0.0135
RINGS = [0.022, 0.030, 0.038]
SAFE_R = RINGS[-1]

# Timeline (seconds)
T = dict(grow=(0.5, 5.0), path=(5.0, 6.1), lights=(5.9, 6.7), robot=(6.2, 8.7),
         star=(8.6, 9.3), snow=(8.8, 9.8), greeting=(9.0, 9.8), sting=11.0, fade=(12.6, 13.0))


# ============================================================ The map
def in_triangle(x, y, tri):
    (ax, ay), (bx, by), (cx, cy) = tri
    d1 = (x - bx) * (ay - by) - (ax - bx) * (y - by)
    d2 = (x - cx) * (by - cy) - (bx - cx) * (y - cy)
    d3 = (x - ax) * (cy - ay) - (cx - ax) * (y - ay)
    has_neg = (d1 < 0) | (d2 < 0) | (d3 < 0)
    has_pos = (d1 > 0) | (d2 > 0) | (d3 > 0)
    return ~(has_neg & has_pos)


def in_tree(x, y):
    """True where the map is free space (inside the tree shape)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = (x >= TRUNK[0]) & (x <= TRUNK[2]) & (y >= TRUNK[1]) & (y <= TRUNK[3])
    for tri in TIERS:
        m = m | in_triangle(x, y, tri)
    return m


def is_free(x, y):
    """Free space AND outside every ornament's safety zone."""
    m = in_tree(x, y)
    for ox, oy in ORNAMENTS:
        m = m & ((np.asarray(x) - ox) ** 2 + (np.asarray(y) - oy) ** 2 > SAFE_R ** 2)
    return m


def segment_free(a, b, resolution=0.004):
    """Check a straight branch by sampling points along it."""
    n = max(2, int(math.dist(a, b) / resolution) + 1)
    t = np.linspace(0, 1, n)
    return bool(np.all(is_free(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)))


# ============================================================ The algorithm: RRT
def rrt(seed: int):
    """Grow a Rapidly-exploring Random Tree from START.

    Each iteration:
      1. sample a random free point q (sometimes the goal itself),
      2. find the nearest node already in the tree,
      3. steer: take one STEP from that node towards q,
      4. keep the new node only if the branch is collision-free,
      5. if the goal is within one STEP, connect it.
    The tree keeps growing after the goal is found, to fill the whole map.
    """
    rng = random.Random(seed)
    nodes, parent, goal_index = [START], [-1], None
    tries = 0
    while len(nodes) < N_NODES and tries < 200_000:
        tries += 1
        if goal_index is None and rng.random() < GOAL_BIAS:
            q = GOAL                                               # 1. sample (goal bias)
        else:
            q = (rng.uniform(0.17, 0.83), rng.uniform(0.15, 0.89))  # 1. sample
            if not is_free(*q):
                continue
        arr = np.array(nodes)
        i = int(np.argmin(((arr - q) ** 2).sum(1)))                # 2. nearest node
        near, d = nodes[i], math.dist(nodes[i], q)
        if d < 1e-9:
            continue
        s = min(STEP, d)                                           # 3. steer
        new = (near[0] + (q[0] - near[0]) * s / d, near[1] + (q[1] - near[1]) * s / d)
        if not segment_free(near, new):                            # 4. collision check
            continue
        nodes.append(new)
        parent.append(i)
        if goal_index is None and math.dist(new, GOAL) < STEP and segment_free(new, GOAL):
            nodes.append(GOAL)                                     # 5. goal reached
            parent.append(len(nodes) - 2)
            goal_index = len(nodes) - 1
    return nodes, parent, goal_index


def path_to(nodes, parent, i):
    """Walk back from node i to the root."""
    out = []
    while i != -1:
        out.append(nodes[i])
        i = parent[i]
    return out[::-1]


def smooth(path, seed, max_span=0.085):
    """Shortcut nearby corners, then round them (Chaikin), staying collision-free."""
    rng, path = random.Random(seed), list(path)
    for _ in range(300):
        if len(path) < 3:
            break
        i, j = sorted(rng.sample(range(len(path)), 2))
        if j - i >= 2 and math.dist(path[i], path[j]) <= max_span and segment_free(path[i], path[j]):
            path = path[:i + 1] + path[j:]
    dense = [path[0]]
    for a, b in zip(path[:-1], path[1:]):
        n = max(1, int(math.dist(a, b) / 0.03))
        dense += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    pts = dense
    for _ in range(4):
        new = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            new += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]),
                    (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        pts = new + [pts[-1]]
    return pts if all(is_free(x, y) for x, y in pts) else path


# ============================================================ Drawing
P = FRAME.to_px
SCALE = FRAME.stage[2]          # world units -> pixels (map is 1 x 1)


def star_shape(c, cx, cy, r_out, r_in):
    for k in range(10):
        r = r_out if k % 2 == 0 else r_in
        a = -math.pi / 2 + k * math.pi / 5
        (c.move_to if k == 0 else c.line_to)(cx + r * math.cos(a), cy + r * math.sin(a))
    c.close_path()


class Scene:
    def __init__(self, seed: int):
        self.nodes, self.parent, goal = rrt(seed)
        if goal is None:
            sys.exit(f"seed {seed}: the tree never reached the star; try another SEED")
        self.path = smooth(path_to(self.nodes, self.parent, goal), seed)
        self.cum = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(self.path[:-1], self.path[1:])])])
        rng = random.Random(seed + 7)
        has_child = set(p for p in self.parent if p >= 0)
        leaves = [i for i in range(len(self.nodes)) if i not in has_child and i != goal]
        rng.shuffle(leaves)
        warm = [pal.rgb(pal.ANSWER), pal.rgb(pal.TEXT)]
        self.lights = [(i, rng.choice(warm), rng.uniform(0.6, 1.6), rng.uniform(0, 6.28)) for i in leaves[:55]]
        srng = random.Random(seed + 11)
        self.snow = [(srng.random(), srng.random(), srng.uniform(0.05, 0.11), srng.uniform(1.0, 2.6),
                      srng.uniform(0, 6.28)) for _ in range(120)]
        self.base = self._base()
        greet = text.font("inter-medium", 40)
        self.greeting = np.zeros((70, FRAME.width, 4), np.uint8)
        from PIL import Image
        g = Image.fromarray(self.greeting)
        text.draw(g, (FRAME.width / 2, 50), "Merry Christmas", greet, pal.rgb255(pal.TEXT), align="center")
        self.greeting = np.array(g)
        self.sting = logo.Sting(FRAME, start=T["sting"])

    def _base(self):
        """Frame (header, footer) plus the gray occupancy grid, drawn once."""
        s, c = render.layer(FRAME.width, FRAME.height)
        n = 54
        x0, y0, w, h = FRAME.stage
        cw, ch = w / n, h / n
        mr, mg, mb = pal.rgb(pal.MAP)
        for gx in range(n):
            for gy in range(n):
                free = bool(in_tree((gx + 0.5) / n, 1 - (gy + 0.5) / n))
                c.set_source_rgba(mr, mg, mb, 0.025 if free else 0.07)
                c.rectangle(x0 + gx * cw + 1.2, y0 + gy * ch + 1.2, cw - 2.4, ch - 2.4)
                c.fill()
        return render.add(FRAME.base(), render.to_bgr(s))

    def point_at(self, f):
        L = self.cum[-1] * f
        i = min(max(int(np.searchsorted(self.cum, L, side="right") - 1), 0), len(self.path) - 2)
        a, b = self.path[i], self.path[i + 1]
        seg = self.cum[i + 1] - self.cum[i]
        u = 0 if seg == 0 else (L - self.cum[i]) / seg
        return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, i

    def render(self, t: float) -> np.ndarray:
        grow = ease_out(phase(t, *T["grow"]))
        path_f = ease_in_out(phase(t, *T["path"]))
        lights = ease_in_out(phase(t, *T["lights"]))
        robot = ease_in_out(phase(t, *T["robot"]))
        star = ease_out(phase(t, *T["star"]))
        snow = phase(t, *T["snow"])
        greet = ease_in_out(phase(t, *T["greeting"]))
        appear = phase(t, 0.0, 0.6)

        em, c = render.layer(FRAME.width, FRAME.height)    # glows
        cr_s, cr = render.layer(FRAME.width, FRAME.height)  # stays crisp
        coral, gold, white = pal.rgb(pal.RISK), pal.rgb(pal.ANSWER), pal.rgb(pal.AGENT)

        # ornaments: coral baubles inside their safety rings (crisp), softly pulsing
        for k, (ox, oy) in enumerate(ORNAMENTS):
            px, py = P(ox, oy)
            pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 0.45 * t + k * 0.9)
            for j, r in enumerate(RINGS):
                cr.set_source_rgba(*coral, (0.6 - 0.17 * j) * (0.7 + 0.3 * pulse) * appear)
                cr.set_line_width(1.0)
                if j == len(RINGS) - 1:
                    cr.set_dash([2.5, 3.5])
                cr.arc(px, py, r * SCALE, 0, 2 * math.pi)
                cr.stroke()
                cr.set_dash([])
            c.set_source_rgba(*coral, 0.28 * appear)
            c.arc(px, py, CORE_R * SCALE * 0.8, 0, 2 * math.pi)
            c.fill()
            cr.set_source_rgba(*coral, 0.95 * appear)
            cr.arc(px, py, CORE_R * SCALE, 0, 2 * math.pi)
            cr.fill()

        # the tree: teal branches, darker at the bottom; the growth front flashes white
        n_show = int(1 + grow * (len(self.nodes) - 1))
        dim = 1.0 - 0.45 * path_f
        c.set_line_width(1.25)
        for i in range(1, n_show):
            (x0, y0), (x1, y1) = P(*self.nodes[self.parent[i]]), P(*self.nodes[i])
            h = (self.nodes[i][1] - 0.15) / 0.75
            front = max(0.0, 1 - (n_show - i) / 60) if grow < 1 else 0.0
            r, g, b = 0.10 + 0.14 * h, 0.50 + 0.34 * h, 0.47 + 0.31 * h
            c.set_source_rgba(r + 0.6 * front, g + 0.15 * front, b + 0.2 * front, min(1, 0.8 * dim + 0.2 * front))
            c.move_to(x0, y0)
            c.line_to(x1, y1)
            c.stroke()
        c.set_source_rgba(0.55, 0.95, 0.90, 0.5 * dim)
        for i in range(n_show):
            x, y = P(*self.nodes[i])
            c.arc(x, y, 1.15, 0, 2 * math.pi)
            c.fill()

        sx, sy = P(*START)
        c.set_source_rgba(*white, 0.85 * appear)
        c.arc(sx, sy, 3.5, 0, 2 * math.pi)
        c.fill()

        # the gold path
        if path_f > 0:
            fx, fy, k = self.point_at(path_f)
            pts = [P(*q) for q in self.path[:k + 1]] + [P(fx, fy)]
            for wdt, a in ((5.5, 0.35), (2.6, 1.0)):
                c.set_source_rgba(*gold, a)
                c.set_line_width(wdt)
                c.move_to(*pts[0])
                for q in pts[1:]:
                    c.line_to(*q)
                c.stroke()

        # twinkling lights on the branch tips
        for idx, col, f, ph in self.lights if lights > 0 else ():
            x, y = P(*self.nodes[idx])
            c.set_source_rgba(*col, lights * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(2 * math.pi * f * t + ph))))
            c.arc(x, y, 2.6, 0, 2 * math.pi)
            c.fill()

        # the star
        stx, sty = P(*STAR)
        star_shape(c, stx, sty, 26, 11)
        c.set_source_rgba(*gold, 0.45 * appear * (1 - star))
        c.set_line_width(1.4)
        c.stroke()
        if star > 0:
            k = 0.6 + 0.4 * star + 0.06 * math.sin(math.pi * t) * star
            star_shape(c, stx, sty, 26 * k, 11 * k)
            c.set_source_rgba(*gold, star)
            c.fill()

        # the robot, with its own safety envelope
        if robot > 0:
            rx, ry, _ = self.point_at(robot)
            px, py = P(rx, ry)
            vis = phase(t, 6.1, 6.4) * (1 - phase(t, 8.75, 9.1))
            c.set_source_rgba(*white, 0.18 * vis)
            c.arc(px, py, 15, 0, 2 * math.pi)
            c.fill()
            cr.set_source_rgba(*white, 0.6 * vis)
            cr.set_line_width(1.2)
            cr.arc(px, py, 15, 0, 2 * math.pi)
            cr.stroke()
            c.set_source_rgba(*white, vis)
            c.arc(px, py, 5, 0, 2 * math.pi)
            c.fill()

        # snow, only on the stage
        if snow > 0:
            for x0, y0, sp, r, ph in self.snow:
                x = x0 + 0.008 * math.sin(2 * math.pi * 0.3 * t + ph)
                px, py = P(x, (y0 - sp * (t - T["snow"][0])) % 1.0)
                c.set_source_rgba(1, 1, 1, 0.55 * snow * (r / 2.6) ** 0.5)
                c.arc(px, py, r, 0, 2 * math.pi)
                c.fill()

        emissive = render.to_bgr(em)
        glow = render.glow(emissive)
        if star > 0:  # extra bloom around the lit star
            bloom = np.zeros((FRAME.height // 4, FRAME.width // 4, 3), np.uint8)
            b, g, r = pal.bgr255(pal.ANSWER)
            cv2.circle(bloom, (int(stx / 4), int(sty / 4)), 9, (int(b * star), int(g * star), int(r * star)), -1)
            glow = cv2.add(glow, cv2.resize(cv2.GaussianBlur(bloom, (0, 0), 10), (FRAME.width, FRAME.height)))

        out = render.add(render.scale(self.base, 0.4 + 0.6 * appear) if appear < 1 else self.base,
                         emissive, glow, render.to_bgr(cr_s))
        if appear < 1:  # header and footer stay sharp from the first frame
            out = render.blend_rgba(out, FRAME.chrome, 0, 0)
        render.blend_rgba(out, self.greeting, 0, int(P(0.5, 0.1)[1]) - 50, greet)
        out = self.sting.apply(out, t)
        fade = 1 - ease_in_out(phase(t, *T["fade"]))
        return out if fade >= 1 else render.scale(out, fade)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    scene = Scene(SEED)
    for warning in FRAME.fit_check():
        print("  note:", warning)
    print(f"  seed {SEED}: {len(scene.nodes)} nodes, path of {len(scene.path)} points")
    if mode == "keyframes":
        for p in export.stills(scene.render, {"key1_growth": 1.6, "key2_path": 7.4,
                                              "key3_final": 10.4, "cover": 10.4}, MEDIA):
            print("  saved", p)
    elif mode == "preview":
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 7.4
        print("  saved", export.stills(scene.render, {"preview": t}, MEDIA)[0])
    elif mode == "video":
        export.video(scene.render, DURATION, FPS, (FRAME.width, FRAME.height),
                     MEDIA / "01-rapidly-exploring-christmas-tree.mp4",
                     MEDIA / "01-rapidly-exploring-christmas-tree.gif")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
