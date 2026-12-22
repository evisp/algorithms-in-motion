"""Export: stills, MP4 and GIF.

render(t) -> BGR image is the only thing an entry has to provide.
MP4: H.264, CRF 16, yuv420p, faststart (sharp, small, plays everywhere).
GIF: 600 px wide, 15 fps, 128 colours (for README previews; aim for < 8 MB).
"""
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

Render = Callable[[float], np.ndarray]


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg not found. On Ubuntu: sudo apt install -y ffmpeg")
    return exe


def stills(render: Render, times: dict[str, float], folder: str | Path) -> list[Path]:
    """Save one PNG per {name: time}."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, t in times.items():
        p = folder / f"{name}.png"
        cv2.imwrite(str(p), render(t))
        paths.append(p)
    return paths


def video(render: Render, duration: float, fps: int, size: tuple[int, int],
          mp4: str | Path, gif: str | Path | None = None, gif_width: int = 600,
          gif_fps: int = 15) -> None:
    """Stream frames straight into ffmpeg, then build the GIF from the MP4."""
    ff = _ffmpeg()
    w, h = size
    mp4, n = str(mp4), int(round(duration * fps))
    os.makedirs(os.path.dirname(mp4) or ".", exist_ok=True)
    enc = subprocess.Popen(
        [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE)
    for k in range(n):
        enc.stdin.write(np.ascontiguousarray(render(k / fps)).tobytes())
        if k % fps == 0:
            print(f"\r  rendering {k / fps:5.1f}s / {duration:.1f}s", end="", flush=True)
    enc.stdin.close()
    enc.wait()
    print(f"\r  rendered {duration:.1f}s -> {mp4}          ")
    if gif:
        subprocess.run(
            [ff, "-y", "-loglevel", "error", "-i", mp4, "-vf",
             f"fps={gif_fps},scale={gif_width}:-1:flags=lanczos,split[a][b];"
             "[a]palettegen=max_colors=128:stats_mode=diff[p];"
             "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
             "-loop", "0", str(gif)], check=True)
        mb = os.path.getsize(gif) / 1e6
        print(f"  gif {mb:.1f} MB -> {gif}" + ("   (over 8 MB: consider a smaller width)" if mb > 8 else ""))
