"""Makes plant.wav or tree.wav, the pretend customer: 45 seconds of silence, then the answers a camera can't show.

Run: uv run --env-file .env tests/live/make_answer.py plant (or tree)
"""

import io
import pathlib
import sys
import wave

from openai import OpenAI

ANSWERS = {
    "plant": "השקיתי אותו לפני יומיים. ואין צורך להזיז אותו, הוא נשאר כאן.",
    "tree": "אני רוצה להוריד את כל העץ. כן, לטחון גם את הגדם, ולקחת את כל העצים והגזם.",
}
subject = sys.argv[1]
sound = OpenAI().audio.speech.create(model="gpt-4o-mini-tts", voice="cedar", input=ANSWERS[subject], response_format="wav")
with wave.open(io.BytesIO(sound.content)) as speech, wave.open(str(pathlib.Path(__file__).parent / f"{subject}.wav"), "wb") as out:
    out.setnchannels(speech.getnchannels())
    out.setsampwidth(speech.getsampwidth())
    out.setframerate(speech.getframerate())
    out.writeframes(bytes(45 * speech.getframerate() * speech.getnchannels() * speech.getsampwidth()))
    out.writeframes(speech.readframes(2**31 - 1 if speech.getnframes() > 10**8 else speech.getnframes()))
