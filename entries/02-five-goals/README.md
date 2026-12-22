<p align="center">
  <img src="media/02-five-goals.gif" alt="A robot pulled by five goals at once stops in the empty middle; following one goal at a time, it reaches all five" width="480">
</p>

# #02 · 5 goals at once.

**Potential fields: when every pull cancels out** · [Algorithms in Motion](../../README.md)

## The idea in 30 seconds

A robot has five goals: Gym, Read, Save, Sleep, Learn. Each goal pulls it like a spring, and the further away the goal, the harder the pull.
When all five pull at once, the robot sets off with confidence and then stops in the middle of the ring, in empty space, trembling. Five taut lines, zero goals reached.

Then nothing about the robot changes, only its plan. The same robot, with the same strength and the same top speed, follows **one goal at a time**.
The field swings round to the first goal, the robot gets there, then moves on to the next. Five out of five.

The robot did not get stronger. It got focused.

## How a potential field works

<table>
  <tr>
    <td width="33%"><img src="media/key1_stuck.png" alt="Five pulls cancel out in the middle"></td>
    <td width="33%"><img src="media/key2_focus.png" alt="One goal at a time"></td>
    <td width="33%"><img src="media/key3_result.png" alt="All five goals reached"></td>
  </tr>
  <tr>
    <td align="center"><sub>1. Five pulls cancel out in empty space</sub></td>
    <td align="center"><sub>2. One pull at a time: the field swings</sub></td>
    <td align="center"><sub>3. All five goals reached</sub></td>
  </tr>
</table>

A potential field is one of the oldest ideas in robot navigation: instead of planning a whole path, the robot just follows a force.
Each goal `g` pulls the robot at position `p` with a force proportional to the distance, `w · (g − p)`, where the weight `w` says how much that goal matters right now.
Every small time step:

1. **Set the weights.** Act 1: all five weights are 1. Act 2: one weight is 1, the others 0. When a weight changes, it is eased, so the field turns smoothly instead of snapping.
2. **Add up the pulls.** `velocity = GAIN · Σ wᵢ (gᵢ − p)`. Each pull wobbles by a few percent (seeded noise), which is what makes the stuck robot tremble.
3. **Limit the speed** to `MAX_SPEED`. The same limit in both acts.
4. **Move** a small step along the velocity.
5. **Check for arrival** (Act 2 only). Within `ARRIVE_RADIUS` of the active goal, it counts as reached and the weight moves on to the next goal.

```text
p = start
every time step dt:
    v = GAIN * sum(w[i] * (goal[i] - p))     # all the pulls together
    if |v| > MAX_SPEED: v = v * MAX_SPEED / |v|
    p = p + v * dt
    if act 2 and |goal[active] - p| < ARRIVE_RADIUS:
        reached[active] = true
        move the weight to the next goal (eased)
```

The teal streamlines in the video are the real field at that moment: they show which way a robot would move from every point on the map.
In Act 1 they all flow into the empty middle; in Act 2 they swing round to the active goal.

## Why the robot stops in the middle

The robot stops where the pulls cancel out, where `Σ wᵢ (gᵢ − p) = 0`. Solve for `p`:

```text
p* = Σ wᵢ gᵢ / Σ wᵢ          the weighted average of the goals
```

With five equal weights, that is the plain average of the five goals: the middle of the ring, about 300 px from every one of them.

This is **not** a local minimum, the usual villain of potential fields. Springs add up to one smooth bowl, `U(p) = ½ Σ wᵢ |p − gᵢ|²`, and a bowl has exactly one lowest point.
The robot is not trapped by a bump in the field: it is exactly where the field sends it. The problem is the plan, not the robot.

`GAIN` and `MAX_SPEED` are the same in both acts. In Act 1 there is five times as much pulling going on, and it still gets nowhere, because the pulls point in different directions.

## Run it

From the repository root, after the [quick start](../../README.md#quick-start):

```bash
cd entries/02-five-goals
python main.py keyframes      # three stills and the cover in media/
python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
python main.py preview 3.8    # one frame at 3.8 s, in media/preview.png
SEED=5 python main.py video   # a different tremble
```

Every run prints where Act 1 ended and when each goal was reached in Act 2.

## Try this

1. **One goal matters more.** In `ACT1_WEIGHTS`, give Sleep a weight of `3`. The robot now stops about 210 px from Sleep instead of 290: closer, but it still reaches nothing. Using the formula above, how heavy must Sleep be before the robot stops inside Sleep's ring while the other four still pull? (Try `40`.)
2. **Move a goal.** In `GOALS`, move Gym to `(0.95, 0.75)`, near the corner. The stuck point follows it, but only by one fifth of the distance Gym moved. Why one fifth?
3. **Change the order.** Set `ORDER = ["Sleep", "Save", "Read", "Gym", "Learn"]`, a star instead of a ring. Every goal is still reached, but the path is much longer and the last one arrives at about 11.7 s, just before the logo. Focus is not enough; the order matters too.
4. **No tremble.** Set `NOISE = 0`. The stuck robot is perfectly still, which is accurate but much less convincing.
5. **A weaker robot.** Set `GAIN = 1.5`. Act 1 still ends in the middle; Act 2 still reaches all five, just slower (the last goal arrives after the logo has started).

## What you can change

All of these are at the top of `main.py`, under *Things to tweak*:

| Setting | Default | What it does |
|---|---|---|
| `SEED` | `1` | Which tremble you get (also set with `SEED=5 python main.py …`) |
| `GAIN` | `4.0` | How strongly each goal pulls, per second |
| `MAX_SPEED` | `0.35` | Top speed, in map widths per second |
| `ARRIVE_RADIUS` | `0.035` | How close counts as reaching a goal |
| `NOISE`, `NOISE_TIME` | `0.04`, `0.06` | How much each pull wobbles, and how quickly |
| `SWITCH_TIME` | `0.35` | Seconds to move the weight from one goal to the next |
| `GOALS` | 5 points | Where the goals are (the map is 1 × 1, y points up) |
| `ORDER` | ring order | Which goal comes first, second… in Act 2 |
| `ACT1_WEIGHTS` | all `1` | How hard each goal pulls in Act 1 |
| `START` | left edge | Where the robot starts |
| `N_PARTICLES`, `FLOW_SPEED`, `STREAK` | `420`, `0.07`, `0.55` | Density, speed and length of the streamlines |
| `T` | timeline | When each phase of the animation starts and ends |

## Going further

The stuck robot here is at the field's only minimum. Real potential fields have a worse problem: **local minima**.
Add obstacles, each pushing the robot away, and the field is no longer a simple bowl. Put a wall between the robot and its goal and there is a spot in front of the wall where the pull of the goal and the push of the wall cancel out.
The robot stops there, short of the goal, even though a path around the wall exists. A U-shaped obstacle is the classic trap.
Planners deal with this by adding random escapes, by building special fields with no local minima (navigation functions), or by searching the map instead of following a force, like the RRT in [entry #01](../01-rapidly-exploring-christmas-tree/).

- Oussama Khatib, *Real-time obstacle avoidance for manipulators and mobile robots*, The International Journal of Robotics Research, 1986. The paper that introduced artificial potential fields.
- Yoram Koren and Johann Borenstein, *Potential field methods and their inherent limitations for mobile robot navigation*, IEEE International Conference on Robotics and Automation, 1991. Local minima, oscillations, and why they are hard to avoid.
- Elon Rimon and Daniel E. Koditschek, *Exact robot navigation using artificial potential functions*, IEEE Transactions on Robotics and Automation, 1992. Navigation functions: fields with a single minimum, at the goal.
- Howie Choset et al., *Principles of Robot Motion: Theory, Algorithms, and Implementations*, MIT Press, 2005. Chapter 4 covers potential functions.

---

<sub>Code: MIT. Video and images: CC BY 4.0, credit "Evis Plaku, Algorithms in Motion".</sub>
