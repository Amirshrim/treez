"""Makes the pretend phone camera, plant.mjpeg or tree.mjpeg, by moving slowly over photos.

Run: uv run tests/live/make_video.py plant (or tree). The tree film is pasted together from different places.
"""

import io
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).parent
FPS, SIZE = 10, 640
WHOLE = (0.5, 0.5, 1.0)  # the middle of the picture (across, down) and its size, as parts of the photo's height
# photo, seconds, where the picture starts and where it ends
SHOTS = {
    "plant": [("plant", 14, (0.6, 0.5, 1.0), (0.6, 0.5, 1.0)), ("plant", 12, (0.83, 0.52, 0.44), (0.83, 0.52, 0.44)),
              ("plant", 10, (0.55, 0.5, 1.0), (0.65, 0.5, 1.0)), ("plant", 12, (0.55, 0.83, 0.33), (0.55, 0.83, 0.33)),
              ("plant", 12, (0.41, 0.33, 0.34), (0.43, 0.36, 0.34)), ("plant", 16, (0.32, 0.79, 0.41), (0.3, 0.79, 0.41))],
    "tree": [("tree", 16, WHOLE, WHOLE), ("wires", 12, (0.6, 0.5, 1.0), (0.5, 0.5, 1.0)), ("house", 14, (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)),
             ("tree", 14, (0.46, 0.8, 0.4), (0.46, 0.85, 0.28)), ("gate", 14, WHOLE, WHOLE), ("yard", 16, (0.4, 0.5, 1.0), (0.6, 0.5, 1.0))],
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
