"""Without an OpenAI key, a call plays what the AI said and saved in an earlier real call, so the whole flow still runs.

The phone shows example.mp4 instead of its camera, because the words belong to that film.
"""

import asyncio
import json
import os
from pathlib import Path

from call import Call

STEPS = json.loads(Path(__file__).with_name("saved_calls.json").read_text())
SECONDS = 4  # between two steps
FILM = Path(__file__).parent.parent / "page" / "example.mp4"


def no_key():
    return not os.environ.get("OPENAI_API_KEY")


class SavedCall(Call):
    async def run(self, offer):
        await self.to_phone({"example": True})
        for number, step in enumerate(STEPS[self.list.subject["thing"]], 1):
            await self.to_phone({"picture": str(number)})
            await self.show_caption(step["said"])
            await asyncio.sleep(SECONDS)
            for detail in step["saved"]:
                await self.save(detail, str(number))
