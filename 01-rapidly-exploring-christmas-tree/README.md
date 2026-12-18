# 01 · Rapidly-exploring Christmas Tree

![Rapidly-exploring Christmas Tree](media/rapidly_exploring_christmas_tree.gif)

A Rapidly-exploring Random Tree (RRT) grows on a gray occupancy map whose free
space has the shape of a Christmas tree. Nobody draws the tree: it appears
because the planner explores all of the free space.

- **Ornaments are obstacles.** Each one is wrapped in layered safety zones; the
  outermost (dashed) ring is the margin the planner may not cross.
- **The gold garland is the planned path**, shortened and smoothed so it stays
  collision-free while weaving between the safety zones.
- **A robot** with its own safety envelope follows the path; the star lights up
  when it reaches the goal.

## Run

```bash
python xmas_rrt.py keyframes   # three stills in media/
python xmas_rrt.py video       # MP4 (1080x1080) + GIF (600 px) in media/
SEED=5 python xmas_rrt.py video  # a different random tree
```

## Things to tweak

| What | Where in `xmas_rrt.py` |
|------|------------------------|
| Tree shape | `TIERS`, `TRUNK` |
| Ornament positions and colors | `ORNAMENTS` |
| Safety-zone radii | `RINGS` (the last one is the planner's limit) |
| Number of nodes, step size | `plan(seed, n_nodes, step)` |
| Timing of each phase | the `T_*` lines at the top of `render()` |
| Caption | end of `render()` |
