"""Rapidly-exploring Christmas Tree.

An RRT grows on a gray occupancy map whose free space is a tiered tree
silhouette. Ornaments are obstacles wrapped in layered safety zones that
the planner must respect. A robot follows the smoothed path to the star.

Requirements: pip install numpy opencv-python cairocffi   (+ ffmpeg on PATH)

Usage:
    python xmas_rrt.py keyframes   # renders a few stills
    python xmas_rrt.py video       # renders the MP4 and GIF (needs ffmpeg)
"""
import math
import os
import random
import sys

import cairocffi as cairo
import cv2
import numpy as np

W = H = 1080
FPS = 24
DURATION = 11.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
os.makedirs(OUT, exist_ok=True)

# ----------------------------------------------------------------- map ----
TIERS = [((0.50, 0.555), (0.175, 0.245), (0.825, 0.245)),
         ((0.50, 0.725), (0.245, 0.445), (0.755, 0.445)),
         ((0.50, 0.885), (0.315, 0.620), (0.685, 0.620))]
TRUNK = (0.458, 0.150, 0.542, 0.250)          # x0, y0, x1, y1
START = (0.50, 0.170)
GOAL = (0.50, 0.855)
STAR = (0.50, 0.905)

# ornaments: (x, y, color)   colors are deep red / gold / ice-blue accents
RED, GOLD, ICE = (0.84, 0.25, 0.32), (0.96, 0.76, 0.33), (0.55, 0.78, 0.95)
ORNAMENTS = [(0.505, 0.335, RED), (0.315, 0.300, GOLD), (0.685, 0.300, ICE),
             (0.575, 0.470, GOLD), (0.420, 0.520, RED), (0.540, 0.635, RED),
             (0.430, 0.715, ICE), (0.555, 0.775, GOLD)]
CORE_R = 0.0135
RINGS = [0.022, 0.030, 0.038]                 # layered safety levels
SAFE_R = RINGS[-1]


def in_tri(x, y, tri):
    (ax, ay), (bx, by), (cx, cy) = tri
    d1 = (x - bx) * (ay - by) - (ax - bx) * (y - by)
    d2 = (x - cx) * (by - cy) - (bx - cx) * (y - cy)
    d3 = (x - ax) * (cy - ay) - (cx - ax) * (y - ay)
    neg = (d1 < 0) | (d2 < 0) | (d3 < 0)
    pos = (d1 > 0) | (d2 > 0) | (d3 > 0)
    return ~(neg & pos)


def in_region(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    m = (x >= TRUNK[0]) & (x <= TRUNK[2]) & (y >= TRUNK[1]) & (y <= TRUNK[3])
    for t in TIERS:
        m = m | in_tri(x, y, t)
    return m


def is_free(x, y):
    m = in_region(x, y)
    for ox, oy, _ in ORNAMENTS:
        m = m & ((np.asarray(x) - ox) ** 2 + (np.asarray(y) - oy) ** 2 > SAFE_R ** 2)
    return m


def seg_free(a, b, res=0.004):
    n = max(2, int(math.dist(a, b) / res) + 1)
    t = np.linspace(0, 1, n)
    return bool(np.all(is_free(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)))


# ------------------------------------------------------------- planner ----
def plan(seed, n_nodes=950, step=0.021):
    rng = random.Random(seed)
    nodes, parent = [START], [-1]
    goal_idx = None
    tries = 0
    while len(nodes) < n_nodes and tries < 200000:
        tries += 1
        if goal_idx is None and rng.random() < 0.04:
            q = GOAL
        else:
            q = (rng.uniform(0.17, 0.83), rng.uniform(0.15, 0.89))
            if not is_free(q[0], q[1]):
                continue
        arr = np.array(nodes)
        i = int(np.argmin(((arr - q) ** 2).sum(1)))
        near = nodes[i]
        d = math.dist(near, q)
        if d < 1e-9:
            continue
        s = min(step, d)
        new = (near[0] + (q[0] - near[0]) * s / d, near[1] + (q[1] - near[1]) * s / d)
        if not seg_free(near, new):
            continue
        nodes.append(new)
        parent.append(i)
        if goal_idx is None and math.dist(new, GOAL) < step and seg_free(new, GOAL):
            nodes.append(GOAL)
            parent.append(len(nodes) - 2)
            goal_idx = len(nodes) - 1
    return nodes, parent, goal_idx


def extract_path(nodes, parent, gi):
    p, i = [], gi
    while i != -1:
        p.append(nodes[i])
        i = parent[i]
    return p[::-1]


def shortcut(path, rng, iters=300, max_span=0.085):
    path = list(path)
    for _ in range(iters):
        if len(path) < 3:
            break
        i, j = sorted(rng.sample(range(len(path)), 2))
        if j - i < 2 or math.dist(path[i], path[j]) > max_span:
            continue
        if seg_free(path[i], path[j]):
            path = path[:i + 1] + path[j:]
    return path


def densify(path, step=0.01):
    out = [path[0]]
    for a, b in zip(path[:-1], path[1:]):
        n = max(1, int(math.dist(a, b) / step))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def chaikin(path, it=4):
    for _ in range(it):
        new = [path[0]]
        for a, b in zip(path[:-1], path[1:]):
            new.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            new.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        new.append(path[-1])
        path = new
    return path


def smooth_path(raw, seed):
    rng = random.Random(seed)
    sc = shortcut(raw, rng)
    sm = chaikin(densify(sc, 0.03), 4)
    if all(is_free(x, y) for x, y in sm):
        return sm
    return chaikin(raw, 3)


# ------------------------------------------------------------- helpers ----
def P(x, y):
    return x * W, (1 - y) * H


def ease_out(t):
    t = min(max(t, 0), 1)
    return 1 - (1 - t) ** 3


def ease_io(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def phase(t, a, b):
    return min(max((t - a) / (b - a), 0.0), 1.0)


def new_surface():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_BEST)
    return s, c


def to_bgr(s):
    s.flush()
    a = np.ndarray((H, W, 4), np.uint8, buffer=s.get_data())
    return a[:, :, :3].copy()


def star_path(c, cx, cy, r_out, r_in, rot=-math.pi / 2):
    for k in range(10):
        r = r_out if k % 2 == 0 else r_in
        a = rot + k * math.pi / 5
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        (c.move_to if k == 0 else c.line_to)(x, y)
    c.close_path()


# --------------------------------------------------------------- scene ----
class Scene:
    def __init__(self, seed):
        self.nodes, self.parent, self.gi = plan(seed)
        assert self.gi is not None, "no path found"
        self.raw = extract_path(self.nodes, self.parent, self.gi)
        self.path = smooth_path(self.raw, seed)
        seg = [math.dist(a, b) for a, b in zip(self.path[:-1], self.path[1:])]
        self.cum = np.concatenate([[0], np.cumsum(seg)])
        self.depth = self._depths()
        rng = random.Random(seed + 7)
        # twinkle lights on leaf-ish nodes away from the path
        kids = np.zeros(len(self.nodes), int)
        for p in self.parent:
            if p >= 0:
                kids[p] += 1
        cand = [i for i in range(len(self.nodes)) if kids[i] == 0 and i != self.gi]
        rng.shuffle(cand)
        palette = [(1.0, 0.86, 0.55), (1.0, 0.95, 0.85), (0.95, 0.45, 0.45), (0.6, 0.82, 1.0)]
        self.lights = [(i, rng.choice(palette), rng.uniform(0.6, 1.6), rng.uniform(0, 6.28))
                       for i in cand[:55]]
        srng = random.Random(seed + 11)
        self.snow = [(srng.random(), srng.random(), srng.uniform(0.05, 0.11),
                      srng.uniform(1.0, 2.6), srng.uniform(0, 6.28)) for _ in range(120)]
        self.base = self._base()

    def _depths(self):
        d = [0] * len(self.nodes)
        for i in range(1, len(self.nodes)):
            d[i] = d[self.parent[i]] + 1
        return d

    # static gray occupancy map
    def _base(self):
        s, c = new_surface()
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgb(0, 0.055, 0.067, 0.086)
        g.add_color_stop_rgb(1, 0.035, 0.043, 0.059)
        c.set_source(g)
        c.paint()
        n = 54
        cs = W / n
        for gx in range(n):
            for gy in range(n):
                x = (gx + 0.5) / n
                y = 1 - (gy + 0.5) / n
                occ = not bool(in_region(x, y))
                if occ:
                    c.set_source_rgba(0.56, 0.62, 0.70, 0.085)
                else:
                    c.set_source_rgba(0.56, 0.62, 0.70, 0.025)
                c.rectangle(gx * cs + 1.2, gy * cs + 1.2, cs - 2.4, cs - 2.4)
                c.fill()
        # vignette
        rg = cairo.RadialGradient(W / 2, H * 0.48, W * 0.25, W / 2, H * 0.48, W * 0.78)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        c.set_source(rg)
        c.paint()
        return to_bgr(s)

    def point_at(self, f):
        L = self.cum[-1] * f
        i = int(np.searchsorted(self.cum, L, side="right") - 1)
        i = min(max(i, 0), len(self.path) - 2)
        a, b = self.path[i], self.path[i + 1]
        seg = self.cum[i + 1] - self.cum[i]
        u = 0 if seg == 0 else (L - self.cum[i]) / seg
        return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, i

    # ---------------------------------------------------------- frame ----
    def render(self, t):
        T_MAP = phase(t, 0.0, 0.6)
        T_GROW = ease_out(phase(t, 0.5, 5.0))
        T_PATH = ease_io(phase(t, 5.0, 6.1))
        T_LIGHT = ease_io(phase(t, 5.9, 6.7))
        T_ROBOT = ease_io(phase(t, 6.2, 8.7))
        T_STAR = ease_out(phase(t, 8.6, 9.3))
        T_SNOW = phase(t, 8.8, 9.8)
        T_TEXT = ease_io(phase(t, 9.0, 9.8))
        T_FADE = 1 - ease_io(phase(t, DURATION - 0.5, DURATION))

        em, c = new_surface()      # emissive layer: gets glow
        c.set_source_rgb(0, 0, 0)
        c.paint()
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)

        # crisp layer: composited after the glow so rings stay sharp
        crs, cr = new_surface()
        cr.set_source_rgb(0, 0, 0)
        cr.paint()

        # safety-zone ornaments (halos pulse softly)
        for k, (ox, oy, col) in enumerate(ORNAMENTS):
            px, py = P(ox, oy)
            pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 0.45 * t + k * 0.9)
            vis = T_MAP
            # faint risk field inside the safety zone (crisp)
            rg = cairo.RadialGradient(px, py, CORE_R * W, px, py, SAFE_R * W)
            rg.add_color_stop_rgba(0, *col, (0.10 + 0.05 * pulse) * vis)
            rg.add_color_stop_rgba(1, *col, 0.0)
            cr.set_source(rg)
            cr.arc(px, py, SAFE_R * W, 0, 2 * math.pi)
            cr.fill()
            for j, r in enumerate(RINGS):
                a = (0.62 - 0.17 * j) * (0.7 + 0.3 * pulse) * vis
                cr.set_source_rgba(*col, a)
                cr.set_line_width(1.0)
                if j == len(RINGS) - 1:
                    cr.set_dash([2.5, 3.5])
                cr.arc(px, py, r * W, 0, 2 * math.pi)
                cr.stroke()
                cr.set_dash([])
            # small soft glow seed for the bauble
            c.set_source_rgba(*col, 0.30 * vis)
            c.arc(px, py, CORE_R * W * 0.8, 0, 2 * math.pi)
            c.fill()
            # bauble core (crisp)
            g = cairo.RadialGradient(px - 4, py - 4, 1, px, py, CORE_R * W)
            g.add_color_stop_rgba(0, min(1, col[0] + 0.12), min(1, col[1] + 0.12),
                                  min(1, col[2] + 0.12), 0.95 * vis)
            g.add_color_stop_rgba(1, col[0] * 0.55, col[1] * 0.55, col[2] * 0.55, 0.95 * vis)
            cr.set_source(g)
            cr.arc(px, py, CORE_R * W, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.65 * vis)
            cr.arc(px - CORE_R * W * 0.36, py - CORE_R * W * 0.38, 2.0, 0, 2 * math.pi)
            cr.fill()

        # RRT edges, coloured by height; the growth front flashes brighter
        n_show = int(1 + T_GROW * (len(self.nodes) - 1))
        dim = 1.0 - 0.45 * T_PATH        # tree recedes slightly once the path is lit
        c.set_line_width(1.25)
        for i in range(1, n_show):
            p = self.parent[i]
            x0, y0 = P(*self.nodes[p])
            x1, y1 = P(*self.nodes[i])
            h = (self.nodes[i][1] - 0.15) / 0.75
            r, g_, b = 0.16 + 0.20 * h, 0.52 + 0.33 * h, 0.34 + 0.14 * h
            front = max(0.0, 1 - (n_show - i) / 60) if T_GROW < 1 else 0.0
            a = (0.78 * dim) + 0.22 * front
            c.set_source_rgba(r + 0.5 * front, g_ + 0.15 * front, b + 0.45 * front, min(a, 1))
            c.move_to(x0, y0)
            c.line_to(x1, y1)
            c.stroke()
        # node dots (very small)
        for i in range(n_show):
            x, y = P(*self.nodes[i])
            c.set_source_rgba(0.55, 0.92, 0.70, 0.55 * dim)
            c.arc(x, y, 1.15, 0, 2 * math.pi)
            c.fill()

        # start marker
        sx, sy = P(*START)
        c.set_source_rgba(0.85, 0.92, 1.0, 0.85 * T_MAP)
        c.arc(sx, sy, 3.5, 0, 2 * math.pi)
        c.fill()

        # golden path (garland)
        if T_PATH > 0:
            fx, fy, k = self.point_at(T_PATH)
            pts = [P(*q) for q in self.path[:k + 1]] + [P(fx, fy)]
            for w, a in ((5.5, 0.35), (2.6, 1.0)):
                c.set_source_rgba(0.98, 0.78, 0.35, a)
                c.set_line_width(w)
                c.move_to(*pts[0])
                for q in pts[1:]:
                    c.line_to(*q)
                c.stroke()

        # twinkle lights
        if T_LIGHT > 0:
            for idx, col, f, ph in self.lights:
                x, y = P(*self.nodes[idx])
                b = T_LIGHT * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(2 * math.pi * f * t + ph)))
                c.set_source_rgba(*col, b)
                c.arc(x, y, 2.6, 0, 2 * math.pi)
                c.fill()

        # star at the apex
        stx, sty = P(*STAR)
        r0 = 26
        star_path(c, stx, sty, r0, r0 * 0.42)
        c.set_source_rgba(0.98, 0.80, 0.38, 0.45 * T_MAP * (1 - T_STAR))
        c.set_line_width(1.4)
        c.stroke()
        if T_STAR > 0:
            sc = 0.6 + 0.4 * T_STAR + 0.06 * math.sin(2 * math.pi * 0.5 * t) * T_STAR
            star_path(c, stx, sty, r0 * sc, r0 * sc * 0.42)
            c.set_source_rgba(1.0, 0.84, 0.42, T_STAR)
            c.fill_preserve()
            c.set_source_rgba(1, 0.97, 0.85, T_STAR)
            c.set_line_width(1.2)
            c.stroke()

        # robot with its own safety envelope
        if 0 < T_ROBOT and t < 9.0 + 0.4:
            rx, ry, _ = self.point_at(T_ROBOT)
            px, py = P(rx, ry)
            vis = phase(t, 6.1, 6.4) * (1 - phase(t, 8.75, 9.1))
            c.set_source_rgba(0.85, 0.95, 1.0, 0.18 * vis)
            c.arc(px, py, 15, 0, 2 * math.pi)
            c.fill()
            c.set_source_rgba(0.85, 0.95, 1.0, 0.6 * vis)
            c.set_line_width(1.2)
            c.arc(px, py, 15, 0, 2 * math.pi)
            c.stroke()
            c.set_source_rgba(1, 1, 1, vis)
            c.arc(px, py, 5, 0, 2 * math.pi)
            c.fill()

        # snow
        if T_SNOW > 0:
            for x0, y0, sp, r, ph in self.snow:
                y = (y0 - sp * (t - 8.8)) % 1.0
                x = x0 + 0.008 * math.sin(2 * math.pi * 0.3 * t + ph)
                px, py = P(x, y)
                c.set_source_rgba(1, 1, 1, 0.55 * T_SNOW * (r / 2.6) ** 0.5)
                c.arc(px, py, r, 0, 2 * math.pi)
                c.fill()

        emis = to_bgr(em)

        # glow at quarter size
        small = cv2.resize(emis, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        g1 = cv2.GaussianBlur(small, (0, 0), 2.2)
        g2 = cv2.GaussianBlur(small, (0, 0), 7.0)
        glow = cv2.addWeighted(g1, 1.1, g2, 0.9 + 1.4 * T_STAR * 0, 0)
        glow = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)
        # extra bloom around the star once lit
        if T_STAR > 0:
            bloom = np.zeros((H // 4, W // 4, 3), np.uint8)
            cv2.circle(bloom, (int(stx / 4), int(sty / 4)), 9,
                       (int(90 * T_STAR), int(190 * T_STAR), int(255 * T_STAR)), -1)
            bloom = cv2.GaussianBlur(bloom, (0, 0), 10)
            glow = cv2.add(glow, cv2.resize(bloom, (W, H)))

        base = cv2.convertScaleAbs(self.base, alpha=0.35 + 0.65 * T_MAP)
        out = cv2.add(base, emis)
        out = cv2.add(out, glow)
        out = cv2.add(out, to_bgr(crs))

        # caption (no glow)
        if T_TEXT > 0:
            ts, tc = new_surface()
            tc.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            tc.set_font_size(40)
            title = "Merry Christmas"
            ext = tc.text_extents(title)
            tc.move_to(W / 2 - ext[4] / 2, H - 72)
            tc.set_source_rgba(0.96, 0.93, 0.86, T_TEXT)
            tc.show_text(title)
            tc.set_font_size(16.5)
            sub = "path found  \u00b7  a rapidly-exploring random tree with safety zones"
            ext = tc.text_extents(sub)
            tc.move_to(W / 2 - ext[4] / 2, H - 40)
            tc.set_source_rgba(0.62, 0.68, 0.76, T_TEXT)
            tc.show_text(sub)
            ts.flush()
            ta = np.ndarray((H, W, 4), np.uint8, buffer=ts.get_data())
            out = cv2.add(out, ta[:, :, :3])

        if T_FADE < 1:
            out = cv2.convertScaleAbs(out, alpha=T_FADE)
        return out


def render_video(sc, mp4_path, gif_path):
    """Stream frames into ffmpeg (MP4), then build a palette-optimised GIF."""
    import subprocess
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4_path],
        stdin=subprocess.PIPE)
    for k in range(int(DURATION * FPS)):
        enc.stdin.write(sc.render(k / FPS).tobytes())
    enc.stdin.close()
    enc.wait()
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", mp4_path, "-vf",
         "fps=15,scale=600:-1:flags=lanczos,split[a][b];"
         "[a]palettegen=max_colors=128:stats_mode=diff[p];"
         "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
         "-loop", "0", gif_path], check=True)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "keyframes"
    seed = int(os.environ.get("SEED", "1"))
    sc = Scene(seed)
    print(f"seed={seed} nodes={len(sc.nodes)} path_pts={len(sc.path)}")
    if mode == "keyframes":
        for name, t in (("key1_growth", 1.5), ("key2_path", 7.4), ("key3_final", 10.2)):
            cv2.imwrite(os.path.join(OUT, f"{name}.png"), sc.render(t))
    elif mode == "seeds":
        cv2.imwrite(os.path.join(OUT, f"seed_{seed}.png"), sc.render(7.4))
    else:
        render_video(sc, os.path.join(OUT, "rapidly_exploring_christmas_tree.mp4"),
                     os.path.join(OUT, "rapidly_exploring_christmas_tree.gif"))


if __name__ == "__main__":
    main()
