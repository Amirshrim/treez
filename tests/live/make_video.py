"""Makes a film by moving slowly over photos from different places: tree.mjpeg is the pretend camera of run.py.

Run: uv run --group live tests/live/make_video.py tree
The film for running without a key, one scene for each step of saved_call.json, is made with "example" and then:
ffmpeg -framerate 30 -i tests/live/example.mjpeg -crf 30 -pix_fmt yuv420p -movflags +faststart page/example.mp4
"""

import io
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).parent
FPS, SIZE = 30, 640  # Chrome plays a pretend camera at 30
WHOLE = (0.5, 0.5, 1.0)  # the middle of the picture (across, down) and its size, as parts of the photo's height
# photo, seconds, where the picture starts and where it ends
SHOTS = {
    "tree": [("tree", 16, WHOLE, WHOLE), ("wires", 12, (0.6, 0.5, 1.0), (0.5, 0.5, 1.0)), ("house", 14, (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)),
             ("tree", 14, (0.46, 0.8, 0.4), (0.46, 0.85, 0.28)), ("gate", 14, WHOLE, WHOLE), ("yard", 16, (0.4, 0.5, 1.0), (0.6, 0.5, 1.0))],
    "example": [("yard", 5, (0.4, 0.5, 1.0), (0.5, 0.5, 1.0)), ("wires", 5, (0.6, 0.5, 1.0), (0.5, 0.5, 1.0)), ("tree", 5, WHOLE, WHOLE),
                ("house", 5, (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)), ("tree", 5, (0.46, 0.8, 0.4), (0.46, 0.85, 0.28)), ("gate", 5, WHOLE, WHOLE),
                ("tree", 5, WHOLE, WHOLE)],
}  # fmt: skip

subject = sys.argv[1]
with (HERE / f"{subject}.mjpeg").open("wb") as video:
    for name, seconds, start, end in SHOTS[subject]:
        photo = Image.open(HERE / f"{name}.jpg").convert("RGB")
        width, height = photo.size
        for frame in range(seconds * FPS):
            part = frame / (seconds * FPS)
            x, y, size = (a + (b - a) * part for a, b in zip(start, end, strict=True))
            side = size * min(width, height)
            left, top = min(max(x * width - side / 2, 0), width - side), min(max(y * height - side / 2, 0), height - side)
            out = io.BytesIO()
            photo.resize((SIZE, SIZE), Image.BICUBIC, (left, top, left + side, top + side)).save(out, "JPEG", quality=85)
            video.write(out.getvalue())
