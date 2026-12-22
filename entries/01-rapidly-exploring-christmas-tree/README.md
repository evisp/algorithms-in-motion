<p align="center">
  <img src="media/01-rapidly-exploring-christmas-tree.gif" alt="An RRT growing into a Christmas tree, with a robot following the gold path to the star" width="480">
</p>

# #01 · A robot grew this tree.

**Rapidly-exploring random tree (RRT) with safety zones** · [Algorithms in Motion](../../README.md)

## The idea in 30 seconds

A robot needs a path from the trunk to the star. It has a map (the gray grid) that tells it where it may go: inside the tree shape.
Instead of searching the map cell by cell, it throws random darts at the map and grows a tree of reachable points towards them.
Nobody draws the Christmas tree: it appears because the planner explores all the free space it is allowed into.

The ornaments are obstacles. Each one sits inside rings of **safety zones**: the robot must keep its distance, and the planner never enters the outer ring.
The branch that reaches the star becomes the **gold path**, and the robot follows it.

## How RRT works

<table>
  <tr>
    <td width="33%"><img src="media/key1_growth.png" alt="The tree growing"></td>
    <td width="33%"><img src="media/key2_path.png" alt="The path found"></td>
    <td width="33%"><img src="media/key3_final.png" alt="The robot arrives"></td>
  </tr>
  <tr>
    <td align="center"><sub>1. The tree grows into free space</sub></td>
    <td align="center"><sub>2. The best branch becomes the path</sub></td>
    <td align="center"><sub>3. The robot follows it to the goal</sub></td>
  </tr>
</table>

Start with a tree that holds only the start point. Then repeat:

1. **Sample** a random point in free space. Now and then, sample the goal itself ("goal bias"), which pulls the tree towards it.
2. **Find the nearest** node already in the tree.
3. **Steer**: take one small step from that node towards the sample.
4. **Check for collisions**: keep the new branch only if it stays in free space and outside every safety zone.
5. **Connect the goal** once a node lands within one step of it.

```text
tree = {start}
repeat:
    q    = random free point            (or the goal, with a small probability)
    near = nearest node in tree to q
    new  = one step from near towards q
    if branch(near, new) is collision-free:
        add new to tree, with parent near
        if new is close to goal: connect goal, path found
```

Why it works so well: big empty regions are more likely to receive random samples, so the tree is pulled into unexplored space. That is the "rapidly exploring" part, and it is why the branches spread evenly through the tree shape.

The path RRT finds is valid but not the shortest, so this entry smooths it afterwards (shortcuts, then rounded corners) and checks that the smooth version is still collision-free. A later entry shows **RRT\***, which keeps rewiring the tree until the path straightens itself.

## Safety zones

A real robot is not a point, and real sensors are not perfect. Planners therefore keep a margin around obstacles.
Here each ornament has three rings, one per level of caution; the planner treats the outer, dashed ring as a wall.
Making the margin bigger makes the robot safer but can close narrow passages: try it below.

## Run it

From the repository root, after the [quick start](../../README.md#quick-start):

```bash
cd entries/01-rapidly-exploring-christmas-tree
python main.py keyframes      # three stills in media/
python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
python main.py preview 7.4    # one frame at 7.4 s, in media/preview.png
SEED=5 python main.py video   # a different random tree
```

## Try this

1. **Another tree.** Run with `SEED=2`, `SEED=3`… Each seed grows a different tree and finds a different path. Which one would you post?
2. **Fewer nodes.** Set `N_NODES = 300`. The path is still found, but the tree no longer fills the shape. How many nodes does it take to see the tree?
3. **Bigger safety zones.** Change the last value of `RINGS` from `0.038` to `0.05`. Do some passages close? Does the path change?
4. **No goal bias.** Set `GOAL_BIAS = 0`. The tree still reaches the star, but notice how it explores more before getting there.
5. **Your own shape.** Edit `TIERS` and `TRUNK` to grow a different shape: a heart, a house, your initials.

## What you can change

All of these are at the top of `main.py`, under *Things to tweak*:

| Setting | Default | What it does |
|---|---|---|
| `SEED` | `1` | Which random tree grows (also set with `SEED=5 python main.py …`) |
| `N_NODES` | `950` | How many nodes the tree grows |
| `STEP` | `0.021` | Length of each branch (the map is 1 × 1) |
| `GOAL_BIAS` | `0.04` | How often the planner samples the goal directly |
| `ORNAMENTS` | 8 points | Where the obstacles are |
| `RINGS` | `0.022, 0.030, 0.038` | Safety-zone radii; the last is the planner's wall |
| `TIERS`, `TRUNK` | tree shape | The free space of the map |
| `T` | timeline | When each phase of the animation starts and ends |

## Going further

- Steven M. LaValle, *Rapidly-exploring random trees: A new tool for path planning*, technical report, Iowa State University, 1998. The original RRT.
- Sertac Karaman and Emilio Frazzoli, *Sampling-based algorithms for optimal motion planning*, The International Journal of Robotics Research, 2011. Introduces RRT\*.
- Steven M. LaValle, *Planning Algorithms*, Cambridge University Press, 2006. The standard textbook, free to read online.

---

<sub>Code: MIT. Video and images: CC BY 4.0, credit "Evis Plaku, Algorithms in Motion".</sub>
