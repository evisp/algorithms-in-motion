# Algorithms in Motion: guidelines for Claude Code

Short, beautiful animations that each explain ONE idea from algorithms, robotics or
machine learning, with open code. Two entries a month in 2027, posted on LinkedIn.
The code is teaching material: readable beats clever.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # installs the aim/ library in editable mode
sudo apt install -y ffmpeg libcairo2     # system packages, if missing
```

## Layout

- `aim/` shared library. Entries import their look from here and never copy it.
  - `palette.py` colors and their meanings
  - `text.py` bundled fonts (Sora for the wordmark only, Inter for everything else)
  - `frame.py` the branded 1080x1350 frame: header, stage, footer
  - `logo.py` wordmark, compact mark, and `Sting` (the closing logo animation)
  - `render.py` cairo layers, glow, compositing; `easing.py` timing; `export.py` stills, MP4, GIF
- `brand/make_brand.py` renders banner, social preview and logo files
- `entries/NN-short-name/` one folder per entry: `main.py`, `README.md`, `media/`
- `templates/entry/` a working starter entry; copy it to begin a new one

## Brand rules

- **Palette (fixed meanings):** teal `EXPLORE` = exploring/searching; gold `ANSWER` = the
  solution, always; coral `RISK` = obstacles, errors; white `AGENT` = the robot;
  violet `COMPARE` = a second series. Map/grid in `MAP` at 3-9% opacity.
  At most five colors per animation, background and text included.
- **Fonts:** Inter for all text. Sora only inside the AiM wordmark.
- **Frame:** always `aim.Frame(number, title, subtitle)`. Title = the hook (short, fits one
  line at 46 px: about 30 characters). Subtitle = the algorithm's name. Header and footer
  stay visible and crisp for the whole loop.
- **Motion:** 10-15 s loops; map fades in (~0.5 s); every movement eased (`aim.easing`);
  result holds ~2 s; then `logo.Sting` (~1.6 s) and a 0.4 s fade to black so it loops.
- **Glow** only on light-emitting things (paths, nodes, agents). Rings, labels, text: crisp.
- The payoff must be visible within the first 3 seconds.

## Code rules for an entry

- Top of `main.py`: a docstring with the commands, then a `# Things to tweak` block with
  every value a reader might change (SEED, counts, sizes, timeline `T`), as named constants.
- The algorithm runs ONCE and records its states; the renderer only reads them.
- The algorithm lives in one clearly named function, ideally under 80 lines, with numbered
  comments that match the steps explained in the entry README.
- `render(t)` returns one BGR frame for any time t; stills, previews and video all use it.
- Fixed random seed, so everyone gets the same video.
- Commands: `python main.py keyframes | video | preview <t>`.
- Keyframes are named `key1_<moment>.png`, `key2_<moment>.png`, `key3_<moment>.png`
  (e.g. `key1_growth`, `key2_path`, `key3_final`) plus `cover.png`; the README shows the three keys.
- Speed target: under 0.2 s per frame. Draw static things once (`Scene._base`).

## Workflow for a new entry

1. Brief: hook, the idea in one sentence, what is on screen, palette roles, timeline.
2. Copy `templates/entry/` to `entries/NN-short-name/`; implement and test the algorithm alone.
3. `python main.py keyframes`; look at the stills and get them approved before the video.
4. `python main.py video`; check frames from the start, middle and end; GIF under 8 MB.
5. Write the entry README (same sections as #01: idea in 30 seconds, how it works with the
   keyframes, run it, try this, what you can change, going further).
6. Add the entry to the gallery table in the main README and update "Next up".
7. Commit as `NN: short description`.

## Definition of done

Plays as a clean loop; uses `Frame`, the palette and the sting; renders from one command;
README with a "Try this" section; listed in the main README gallery.

## Never commit

`.venv/`, scratch renders, `*:Zone.Identifier` files (see `.gitignore`).
