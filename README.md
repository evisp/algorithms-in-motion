<p align="center">
  <img src="brand/banner.png" alt="AiM, Algorithms in Motion" width="100%">
</p>

<p align="center">
  Short animations that each explain one idea from algorithms, robotics or machine learning,<br>
  with open code you can run, change and learn from.
</p>

<p align="center">
  <b>Here from LinkedIn?</b> Click any animation to see how it works, step by step.
</p>

<p align="center">
  <a href="#gallery">Gallery</a> ·
  <a href="#extras">Extras</a> ·
  <a href="#next-up">Next up</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-each-entry-works">How each entry works</a> ·
  <a href="#about">About</a>
</p>

---

## Gallery

<table>
  <tr>
    <td width="33%" align="center" valign="top">
      <a href="entries/01-rapidly-exploring-christmas-tree/">
        <img src="entries/01-rapidly-exploring-christmas-tree/media/01-rapidly-exploring-christmas-tree.gif" alt="An RRT growing into a Christmas tree">
      </a>
      <br><b>#01 · A robot grew this tree.</b>
      <br><sub>Rapidly-exploring random tree with safety zones</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <a href="entries/02-five-goals/">
        <img src="entries/02-five-goals/media/02-five-goals.gif" alt="A robot pulled by five goals at once stops in the empty middle, then reaches all five one at a time">
      </a>
      <br><b>#02 · 5 goals at once.</b>
      <br><sub>Potential fields: when every pull cancels out</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <a href="entries/03-open-vs-closed-loop/">
        <img src="entries/03-open-vs-closed-loop/media/03-open-vs-closed-loop.gif" alt="Two robots in the same wind: a comet that launches big and drifts off, and a string of small corrected steps that arrives">
      </a>
      <br><b>#03 · Motivation is open-loop.</b>
      <br><sub>Feedback control: small corrections beat a big start</sub>
    </td>
  </tr>
</table>

## Extras

Longer pieces outside the numbered series, for ideas that need more than a few seconds.

<table>
  <tr>
    <td width="45%" align="center" valign="top">
      <a href="extras/992-goals/">
        <img src="extras/992-goals/media/992-goals.gif" alt="Hills rising over a football pitch where Cristiano Ronaldo scored from, then flattening into a heat map">
      </a>
    </td>
    <td width="55%" valign="top">
      <h3>992 goals, one heat map.</h3>
      <sub>Kernel density estimation</sub>
      <p>Where does Cristiano Ronaldo score from? Plot his goals and you get hundreds of overlapping dots. Put a small hill on every dot, add the hills up, and a map appears.</p>
      <p><b>Half of the goals on the map come from an area one sixth the size of the penalty box.</b></p>
      <p><sub>The map uses the 552 non-penalty goals with a known shot position.</sub></p>
      <p>
        <a href="extras/992-goals/">How it works</a> ·
        <a href="extras/992-goals/media/992-goals.mp4">Full video (90 s)</a> ·
        <a href="#make-the-992-goals-video">Make it yourself</a>
      </p>
    </td>
  </tr>
</table>

## Next up

Two new entries a month in 2027.

**#04 · How GPS finds your route.** Dijkstra's algorithm spreading across the streets of Tirana.

Coming later:

- **Circles that draw a heart.** A Fourier series, just in time for Valentine's Day.
- **The tree that straightens itself.** RRT\*, the sequel to entry #01.

## Quick start

Tested on Ubuntu with Python 3.10+.

```bash
sudo apt install -y python3-venv ffmpeg libcairo2
git clone https://github.com/evisp/algorithms-in-motion.git
cd algorithms-in-motion
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cd entries/01-rapidly-exploring-christmas-tree
python main.py keyframes    # three stills, in seconds
python main.py video        # the full MP4 and GIF, about 20 seconds
```

The results land in that entry's `media/` folder.

### Make the 992 goals video

After the setup above, from the repository root:

```bash
source .venv/bin/activate
cd extras/992-goals
pip install -r requirements.txt
python data.py              # once: downloads about 100 MB of shot data
python main.py keyframes    # three stills and the cover, in seconds
python main.py video        # the 90-second MP4 and the GIF, several minutes
```

The video is saved as `extras/992-goals/media/992-goals.mp4`.

## How each entry works

Every entry is one folder with three things:

| | |
|---|---|
| **The idea** | A README that explains the concept in plain words, like a short tutorial. |
| **The code** | One `main.py`: the algorithm in a single, commented function, kept separate from the drawing. |
| **Try this** | Small changes to make yourself, so the animation becomes an exercise. |

All entries share the [`aim/`](aim/) library for the look: palette, fonts, the branded frame, glow and export.
In every animation, the colors mean the same thing:

| Color | Meaning |
|---|---|
| Teal `#3DD6C6` | exploring, searching, learning in progress |
| Gold `#F5C451` | the answer: the path found, the best result |
| Coral `#FF5D73` | risk: obstacles, errors |
| White `#EEF2F6` | the robot or agent |
| Violet `#A78BFA` | a second series when comparing methods |

## Repository layout

```
algorithms-in-motion/
├── aim/          shared library: palette, fonts, frame, logo, rendering, export
├── brand/        logo and banner files (rendered by brand/make_brand.py)
├── entries/      one folder per entry: main.py, README.md, media/
├── extras/       longer pieces outside the numbered series
├── templates/    a working starter entry to copy for the next one
└── CLAUDE.md     guidelines for building new entries with Claude Code
```

## License

Code: [MIT](LICENSE). Videos, images and texts: [CC BY 4.0](LICENSE-CONTENT.md), so you can reuse them with credit.
Football data used by the extras belongs to its providers and is not covered by these licenses.
Fonts: Sora and Inter, under the [SIL Open Font License](aim/fonts/).

## About

Made by **Evis Plaku**: researcher in autonomous navigation and motion planning, lecturer, and educator.
The series turns ideas from robotics research and the classroom into short animations, one idea at a time.

If an animation helped you understand something, a star on the repo helps others find it.
