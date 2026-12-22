<p align="center">
  <img src="media/03-open-vs-closed-loop.gif" alt="Two robots climb to the same goal in the same wind: one launches like a comet and drifts away; the other takes small corrected steps, like beads on a string, and arrives" width="480">
</p>

# #03 · Motivation is open-loop.

**Feedback control: small corrections beat a big start** · [Algorithms in Motion](../../README.md)

## The idea in 30 seconds

Two robots start at the same spot and want to reach the same gold goal at the top. For 30 days a wind blows, mostly against the climb and a little sideways. Neither robot knows the wind in advance.

**Robot A** makes a perfect plan on Day 0: one huge push straight at the goal, fading over time. Without wind, the plan would land exactly on the goal. Then it never looks again.
It shoots ahead like a comet, and for ten days it looks like it has won. But the push runs out, the wind keeps blowing, and A drifts further and further from its plan. Its trail turns coral.

**Robot B** takes one small step a day. Before each step it checks where it is and aims at the goal again. The wind pushes it off course every day, and every day it corrects.
On Day 17 it passes A. On Day 30 it arrives.

A comet against a string of beads.

## How it works

<table>
  <tr>
    <td width="33%"><img src="media/key1_launch.png" alt="A launches and shoots ahead"></td>
    <td width="33%"><img src="media/key2_pass.png" alt="B passes A"></td>
    <td width="33%"><img src="media/key3_result.png" alt="B arrives, A has drifted away"></td>
  </tr>
  <tr>
    <td align="center"><sub>1. A launches and leads</sub></td>
    <td align="center"><sub>2. Day 17: A's push is gone, B passes it</sub></td>
    <td align="center"><sub>3. Day 30: B arrives, A is far off</sub></td>
  </tr>
</table>

Both robots live in the same simulation, and the renderer only replays what it recorded. Every small time step (48 per day):

1. **The wind blows.** The same wind, at the same moment, for both robots: a steady push plus gentle gusts.
2. **A follows its plan.** Its push points along the dashed line to the goal and fades like `u0 · e^(−day / DECAY)`. `u0` is chosen so that, with no wind, A lands exactly on the goal on Day 30. A never measures where it is.
3. **B checks** (at the start of each day). It measures where it is and aims straight at the goal: the thin teal flash.
4. **B steps.** One small, eased step of length `STEP` in that direction, then the wind pushes it for the rest of the day. Each step leaves a teal bead behind.
5. **B arrives** when a check finds the goal less than one step away: that last step reaches it.

```text
every day:
    B: look where you are; aim at the goal          # the check (closed loop)
    for each small time step dt of the day:
        wind = steady wind + gusts                  # the same for both
        A += planned_push(day) * dt + wind * dt     # decided on Day 0 (open loop)
        B += part of one small step + wind * dt
```

The fine teal thread shows the effect of every check: each zig is a step towards the goal, each zag is a day of wind. The beads line up because each step undoes yesterday's drift.

## Open loop, closed loop

**Open loop** means acting without checking the result. You decide everything up front, then carry it out. It works perfectly when the world behaves exactly as the plan assumed, and it has no way to notice when it doesn't. A's plan was not wrong; it was made for a world without wind.

**Closed loop** means measuring the result and using it to decide the next action. The measurement "closes the loop" from what happened back to what you do next. B does not need to know the wind: it only needs to notice where the wind has put it.

Effort, stated plainly: A's first day moves it 3.2 times as far as one step of B. But over 30 days B's steps add up to 70% more than A's push (1.70 D against 1.00 D, where D is the distance to the goal). B does not win by spending less. It wins by checking, and by continuing.

And one surprise: **starting bigger would not have helped A.** However its push is shaped, it adds up to exactly one D along the plan, so A always ends where the plan ends plus everything the wind did. Try it below.

## Run it

From the repository root, after the [quick start](../../README.md#quick-start):

```bash
cd entries/03-open-vs-closed-loop
python main.py keyframes      # three stills and the cover in media/
python main.py video          # MP4 (1080x1350) and GIF (600 px) in media/
python main.py preview 6.5    # one frame at 6.5 s, in media/preview.png
SEED=5 python main.py video   # different gusts
```

Every run prints how far A misses (with and without wind), when B passes A, when B arrives, and the effort of each robot.

## Try this

1. **Turn the wind off.** Set `WIND_ON = False`. A's plan is now perfect: it leads for 17 days and lands exactly on the goal, without ever checking. Open loop works when the world matches the plan. (B still gets there first, on Day 18, because its steps were sized for a windy world.)
2. **Check less often.** Set `CHECK_EVERY = 5`. B still steps every day, but it only looks every fifth day and keeps its old aim in between. On Day 29 it passes within 4 px of the goal without knowing it, walks on, and never arrives. Close is not the same as arrived when nobody is looking.
3. **Make B's step smaller than the wind.** Set `STEP = 0.02`. The wind moves about 0.026 D a day, more than B can step. B checks and aims perfectly every day and still slides backwards. Feedback cannot fix a step that is too small.
4. **Find the Day 30 window.** Arriving exactly on Day 30 is a narrow window: B climbs only about 0.035 D a day after the wind. With seed 1, any `STEP` from about `0.0562` to `0.0572` arrives on Day 30. At `0.056` B ends 24 px short; at `0.0575` it arrives on Day 29, at `0.06` on Day 27. How small a change in daily effort moves the finish by a day?
5. **Start bigger.** Set `DECAY = 2`: a shorter, much stronger launch. A now peaks on Day 6, higher than before, and still misses by exactly the same 555 px. Then try `DECAY = 10`.

## What you can change

All of these are at the top of `main.py`, under *Things to tweak*:

| Setting | Default | What it does |
|---|---|---|
| `SEED` | `1` | Which gusts you get (also set with `SEED=5 python main.py …`) |
| `DAYS` | `30` | Length of the story, in days |
| `DECAY` | `5.0` | How quickly A's push fades, in days |
| `STEP` | `0.0567` | B's daily step, as a fraction of the distance D |
| `CHECK_EVERY` | `1` | B measures and re-aims every this many days |
| `STEP_TIME` | `0.3` | Part of the day B's step takes |
| `WIND_DOWN`, `WIND_SIDE` | `0.022`, `0.013` | The steady wind, in D per day: against the climb, and to the right |
| `GUSTS` | `0.3` | How much the gusts change the wind (about ±30%) |
| `WIND_ON` | `True` | Turn the wind off to see A's plan work |
| `START`, `GOAL` | low, top | Where the robots start and where the goal is (0..1, y up) |
| `OFF_PLAN` | `0.25` | How far off its plan (in D) A's trail turns fully coral |
| `COMET_DAYS` | `2.5` | Length of A's bright comet tail |
| `T` | timeline | When each phase of the animation starts and ends |

## Going further

B is a very simple feedback controller: measure the error (where the goal is, from here), then act to reduce it. Control engineering refines this in a few big steps.

- **P control** (proportional): make the correction proportional to the error, big when far, small when close. B uses a fixed-size step instead, which is like a proportional controller whose output is capped.
- **PID control**: add an **I** term, which sums past errors and slowly learns to lean into a steady wind, and a **D** term, which reacts to how fast the error changes and damps overshoot. PID controllers run most of the machines around you, from thermostats to drones.
- **MPC** (model predictive control): **replan at every step.** Make a full plan like A, carry out only its first step, measure where you are, and plan again. It combines A's foresight with B's feedback, and it is how many self-driving cars and robots move.

- Nicolas Minorsky, *Directional stability of automatically steered bodies*, Journal of the American Society for Naval Engineers, 1922. The first analysis of PID control, written for steering ships.
- Karl Johan Åström and Richard M. Murray, *Feedback Systems: An Introduction for Scientists and Engineers*, Princeton University Press, 2008 (second edition 2021). A clear introduction to feedback, free to read online.
- James B. Rawlings, David Q. Mayne and Moritz M. Diehl, *Model Predictive Control: Theory, Computation, and Design*, Nob Hill Publishing, second edition, 2017. The standard reference for MPC.

---

<sub>Code: MIT. Video and images: CC BY 4.0, credit "Evis Plaku, Algorithms in Motion".</sub>
