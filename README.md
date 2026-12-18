# Algorithms in Motion

Short animated visualizations of ideas from robotics, motion planning and
machine learning. Each entry is one self-contained folder with its code,
a short explanation and the rendered media.

| #  | Title | Idea | Preview |
|----|-------|------|---------|
| 01 | [Rapidly-exploring Christmas Tree](01-rapidly-exploring-christmas-tree/) | An RRT grows inside a tree-shaped free space; ornaments are obstacles with safety zones | [GIF](01-rapidly-exploring-christmas-tree/media/rapidly_exploring_christmas_tree.gif) |

## Setup (Ubuntu)

```bash
sudo apt update && sudo apt install -y python3-venv ffmpeg libcairo2
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Then run any entry from its folder, for example:

```bash
cd 01-rapidly-exploring-christmas-tree
python xmas_rrt.py video
```

## Adding a new entry

1. Create a folder `NN-short-name/` with the script, a `README.md` and a `media/` folder.
2. Add any new libraries to `requirements.txt`.
3. Add a row to the table above.
