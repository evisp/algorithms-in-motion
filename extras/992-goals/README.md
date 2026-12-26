<p align="center">
  <img src="media/992-goals.gif" alt="A landscape of hills rising over a football pitch, then flattening into a heat map" width="480">
</p>

# Extra · 992 goals, one heat map.

**Kernel density estimation (KDE)** · [Algorithms in Motion](../../README.md) · [full video (90 s)](media/992-goals.mp4)

## The idea in 30 seconds

By 23 December 2026 Cristiano Ronaldo had scored 992 career goals. Plot where he shot from and you get hundreds of dots, so many on top of each other that you cannot tell where he scores most.

KDE turns dots into a map. Give every dot a small, smooth hill. Where hills overlap, add them up. High ground now means "many goals from around here", and seen from above the landscape is a heat map.

The result: **half of the goals on the map come from an area one sixth the size of the penalty box**, just in front of the goal.

## How it works

<table>
  <tr>
    <td width="33%"><img src="media/key1_goals.png" alt="Lines from every shot to the goal"></td>
    <td width="33%"><img src="media/key2_hills.png" alt="Three hills adding up"></td>
    <td width="33%"><img src="media/key3_map.png" alt="The final heat map"></td>
  </tr>
  <tr>
    <td align="center"><sub>1. Every goal with a known position</sub></td>
    <td align="center"><sub>2. One hill per goal; overlaps add up</sub></td>
    <td align="center"><sub>3. From above: the heat map</sub></td>
  </tr>
</table>

The numbers match the comments in `kde()` in `main.py`:

1. **Give every point a hill**: a Gaussian bump, highest at the point and fading out around it.
2. **Add the hills up** at every cell of a grid.
3. **Scale** each hill so that it holds exactly one goal, whatever its width.

```text
for every grid cell c:
    density(c) = sum over goals g of  exp(-distance(c, g)^2 / (2 * width^2))
    density(c) = density(c) / (2 * pi * width^2)
```

## The one choice that matters

The **hill width** (the "bandwidth") decides what you see. At 0.5 m the map is nervous: you see single goals. At 5 m everything melts into one blob. Here 1.8 m was chosen by eye. A common rule of thumb (Scott's rule) suggests about 2.4 m, and the main hot spot stays in the same place.

There is a second choice: **penalties are left out**. They are all taken from the same spot, so they would build one huge peak and hide everything else.

## Run it

From the repository root, after the [quick start](../../README.md#quick-start):

```bash
cd extras/992-goals
pip install -r requirements.txt
python data.py                # once: about 100 MB of downloads, builds data/goals.csv
python main.py keyframes      # stills in media/
python main.py video          # MP4 and GIF in media/ (several minutes)
python main.py preview 66     # one frame at 66 s, in media/preview.png
```

## Try this

1. **Put the penalties back.** In `Scene.__init__`, change `self.use` to keep every known position. What happens to the rest of the map?
2. **Another width.** Set `WIDTH = 1.0`, then `3.0`. Which would you trust, and why?
3. **One club at a time.** Filter `self.use` by `g.team` (`RMA`, `JUV`, `NAS`, `POR`...). Does his hot spot move closer to goal with age?
4. **Another hill.** Replace the Gaussian in `kde()` with a flat disc. Why does the map look rougher?

## What you can change

| Setting | Default | What it does |
|---|---|---|
| `WIDTH` | `1.8` | Hill width of the final map, in metres |
| `NARROW`, `WIDE` | `0.5`, `5.0` | The two bad examples |
| `HEIGHT` | `7.5` | How tall the highest hill is drawn |
| `TRIO` | three goal numbers | The goals used to explain the idea |
| `SPOTLIGHT` | three goals | Goals that get a slow-motion moment and a caption |
| `CAMERA`, `T` | timeline | Where the camera is, and when each part starts |

Some captions state results (for example "one sixth"). Check them if you change `WIDTH` or the goals.

## About the data

| | Goals |
|---|---|
| Career goals, 23 Dec 2026 | 992 |
| With a known shot position | 701 |
| ...minus penalties: used for the heat map | 552 |

The counter in the video shows 186 penalties because it counts all of them; 149 have a known position, and 701 - 149 = 552.

Shot positions are public mostly from 2011 on. His first years at Manchester United and most of his first two seasons at Real Madrid are missing, so this is a map of the goals we can locate, not of all 992. Positions are the providers' estimates, not exact measurements.

- Shot positions: Opta data collected by [pannadata](https://github.com/peteowen1/pannadata); one goal from [StatsBomb open data](https://github.com/statsbomb/open-data) and two from [Understat](https://understat.com).
- Goal list: [ronaldo-career-intelligence](https://github.com/JunayedParves/ronaldo-career-intelligence), plus goals 986 to 992 added by hand.

The data belongs to its providers and is **not** included in this repository or covered by its licences; `data.py` downloads it to your machine. This is an independent, educational project, not affiliated with any player, club or data provider.

## Going further

- Murray Rosenblatt, *Remarks on some nonparametric estimates of a density function*, The Annals of Mathematical Statistics, 1956.
- Emanuel Parzen, *On estimation of a probability density function and mode*, The Annals of Mathematical Statistics, 1962.
- Bernard W. Silverman, *Density Estimation for Statistics and Data Analysis*, Chapman and Hall, 1986.

---

<sub>Code: MIT. Video and images: CC BY 4.0, credit "Evis Plaku, Algorithms in Motion".</sub>
