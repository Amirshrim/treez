"""Runs the agent that checks a visit's film with the real model. It costs about a cent.

Run: uv run --env-file .env tests/live/check_film.py <a voice recording, such as words.m4a>
The pictures are the photos in this folder. On a Mac, make the recording with: say -o words.m4a "Take it down. ..."
"""

import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "backend"))

from film_check import Picture, check, listen

recording = Path(sys.argv[1])
photos = [Path(__file__).with_name(f"{name}.jpg") for name in ("wires", "tree", "house", "yard", "gate")]
pictures = [
    Picture(picture="data:image/jpeg;base64," + base64.b64encode(photo.read_bytes()).decode(), second=5 * number)
    for number, photo in enumerate(photos)
]
words = listen(recording.name, recording.read_bytes())
print("Heard:", words)
for title, seen in (("Film", pictures), ("Voice only", [])):
    print(f"\n{title}")
    for name, detail in check(words, seen).items():
        print(f"  {name}: {detail['answer']} (the model said {detail['seen']}, {detail['state']}). {detail['note']}")
