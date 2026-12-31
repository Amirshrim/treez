"""Makes tree.wav, the pretend customer: 45 seconds of silence, then the answers a camera can't show.

Run: uv run --env-file .env tests/live/make_answer.py
"""

import io
import pathlib
import wave

from openai import OpenAI

ANSWER = (
    "I want the whole tree removed. Yes, grind the stump too, and take all the wood and chips away. "
    "The gate is 42 inches, so only people fit through. The way to the street is long, and it slopes."
)
sound = OpenAI().audio.speech.create(model="gpt-4o-mini-tts", voice="cedar", input=ANSWER, response_format="wav")
with wave.open(io.BytesIO(sound.content)) as speech, wave.open(str(pathlib.Path(__file__).parent / "tree.wav"), "wb") as out:
    out.setnchannels(speech.getnchannels())
    out.setsampwidth(speech.getsampwidth())
    out.setframerate(speech.getframerate())
    out.writeframes(bytes(45 * speech.getframerate() * speech.getnchannels() * speech.getsampwidth()))
    out.writeframes(speech.readframes(2**31 - 1 if speech.getnframes() > 10**8 else speech.getnframes()))
