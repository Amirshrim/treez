"""Without an OpenAI key, a call plays what the AI said and saved in two real calls, so the whole flow still runs.

The phone shows example.mp4 instead of its camera, because the words belong to that film.
"""

import asyncio
import json
import os
from pathlib import Path

import storage
from call import Call

STEPS = json.loads(Path(__file__).with_name("saved_call.json").read_text())
SECONDS = 5  # each step, and each scene of the film
FILM = Path(__file__).parent.parent / "page" / "example.mp4"


def keep_sample_film(number):
    """The sample film counts as this request's film."""
    storage.videos().joinpath(f"{number}.mp4").write_bytes(FILM.read_bytes())
    storage.update_request(number, video=f"{number}.mp4")


def no_key():
    return not os.environ.get("OPENAI_API_KEY")


class SavedCall(Call):
    async def run(self, offer):
        await self.to_phone({"example": True})
        for number, step in enumerate(STEPS, 1):
            await self.to_phone({"picture": str(number)})
            await self.show_caption(step["said"])
            await asyncio.sleep(SECONDS)
            for detail in step["saved"]:
                await self.save(detail, str(number))
