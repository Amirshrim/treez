"""One filming call: connects the phone to OpenAI's live model and fills the checklist while they talk.

Picture and sound go straight between the phone and OpenAI. Everything else goes through here:
the phone never sees the key, and it can't send the model any command.
"""

import asyncio
import json
import time

from openai import AsyncOpenAI

from checklist import Checklist
from height import may_measure
from price import price_range
from prompts import CLOSING, GREETING, LANGUAGES, MOVING_ON, SAFE_LINE, SAVE, UNSAFE, meanings, save_tool, talk

LIVE_MODEL = "gpt-live-1.2"  # sees video and speaks
SAVE_MODEL = "gpt-6-luna"  # turns what was said into checklist entries
MAX_SECONDS = 180
QUIET_SECONDS = 9  # after this much silence, ask again
ITEM_SECONDS = 20  # after this long on one item, move on to another


class Call:
    def __init__(self, language, to_phone, business):
        self.list = Checklist()
        self.language = language if language in LANGUAGES else "en"
        self.business = business  # the company, for its rates and its owner's name
        self.to_phone = to_phone  # sends one message to the phone
        self.caption = ""
        self.last_voice = time.monotonic()
        self.current, self.current_since = None, 0  # the item we are asking for
        self.pictures = {}  # what the phone showed each time the model asked to save something: id -> (picture, second in the video)
        self.waiting_results = False
        self.closing = False

    async def run(self, offer):
        """Runs until the call is closed. `offer` is the phone's WebRTC offer."""
        client = AsyncOpenAI()  # the key comes from OPENAI_API_KEY
        nothing = {"data_channel": {"allowed_client_events": [], "allowed_server_events": []}}
        session = {
            "model": LIVE_MODEL,
            "instructions": talk(self.language, self.business["owner"]),
            "client": nothing,
            "delegation": {
                "type": "responses",
                "responses": {
                    "model": SAVE_MODEL,
                    "instructions": SAVE.format(
                        language={"he": "Hebrew", "en": "English"}[self.language],
                        meanings=meanings(),
                    ),
                    "tools": [save_tool()],
                },
            },
        }
        call = await client.live.create(session=session, transport={"type": "webrtc", "sdp": offer})
        await self.to_phone({"answer": call.transport.sdp})
        async with client.live.sideband.connect(session_id=call.session.id) as self.model:
            timer = asyncio.create_task(self.keep_going())
            try:
                async for event in self.model:
                    await self.handle(event)
                    if event.type == "session.closed":
                        print(f"Call ended: {event.reason}, {event.usage.seconds:.0f} seconds", flush=True)
                        break
            finally:
                timer.cancel()

    async def close(self):
        await self.model.send({"type": "session.close"})

    async def speak(self, text):
        """The live model says this in its own words."""
        self.last_voice = time.monotonic()
        await self.model.send({"type": "session.commentary.append", "content": text, "delegation_id": None})

    async def keep_going(self):
        """Greets, breaks long silences by asking for the next item, and ends the call when its time is over."""
        started = time.monotonic()
        await self.ask_next(GREETING[self.language] + " ")
        while time.monotonic() - started < MAX_SECONDS:
            await asyncio.sleep(0.5)
            quiet = time.monotonic() - self.last_voice
            if self.closing and quiet > 3:
                break  # everything is collected and the goodbye was said
            if self.current and time.monotonic() - self.current_since > ITEM_SECONDS:
                self.list.tries[self.current] += 1
                await self.ask_next(MOVING_ON[self.language] + " ")
            elif quiet > QUIET_SECONDS:
                await self.ask_next()
        await self.close()

    async def move_to_next(self):
        """Shows the phone which item is next, and returns the sentence that asks for it."""
        item = self.list.next()
        if item is None:
            self.closing, self.current = True, None
            return CLOSING[self.language]
        if item["id"] != self.current:
            self.current, self.current_since = item["id"], time.monotonic()
            await self.to_phone({"next": item["id"]})
        return item["ask"][self.language]

    async def ask_next(self, opening=""):
        await self.speak(opening + await self.move_to_next())

    async def handle(self, event):
        if event.type == "session.output_transcript.delta":
            await self.show_caption(event.delta)
        elif event.type == "session.input_transcript.delta":
            self.last_voice = time.monotonic()
            self.caption = ""
        elif event.type == "session.delegation.created":
            await self.to_phone({"picture": event.delegation.id})  # the model has just seen something: ask the phone for a picture of it
        elif event.type == "response.event":
            await self.handle_saving(event.event, event.delegation_id)
        elif event.type == "error":
            print("OpenAI:", event.error.message, flush=True)

    async def show_caption(self, words):
        if time.monotonic() - self.last_voice > 1.5:
            self.caption = ""  # a pause: this is a new sentence
        self.last_voice = time.monotonic()
        self.caption += words
        await self.to_phone({"caption": self.caption.strip()})
        if UNSAFE.search(self.caption):
            print("Unsafe instruction corrected:", self.caption, flush=True)
            self.caption = ""
            await self.speak(SAFE_LINE[self.language])

    async def save(self, detail, moment):
        """Adds one detail to the checklist, if the checklist accepts it, and shows it on the phone. `moment` is its picture's id."""
        item = detail["item"]
        picture, second = self.pictures.get(moment, (None, 0))
        if self.list.save(**detail, picture=picture, second=second):
            found = self.list.found[item]
            print("Saved:", json.dumps(detail, ensure_ascii=False), flush=True)
            shown = {"id": item, "state": found["state"], "note": found["note"], "moment": moment}
            await self.to_phone(
                {
                    "found": shown,
                    "score": self.list.score(),
                    "range": price_range(self.list.found, self.business["rates"]),
                    "measure": may_measure(self.list.found, self.list.near_wires),
                }
            )

    async def handle_saving(self, event, moment):
        """The saving model asks us to save an item; we save it and answer with what is still missing."""
        if event["type"] == "response.output_item.done" and event["item"]["type"] == "function_call":
            try:
                form = json.loads(event["item"]["arguments"])
                if form.get("near_wires") and not self.list.near_wires:
                    self.list.near_wires = True
                    await self.to_phone({"measure": False})
                for note in form.get("other_things", []):
                    self.list.add_other_thing(note, self.pictures.get(moment, (None, 0))[1])
                for detail in form["items"]:
                    await self.save(detail, moment)
            except (ValueError, KeyError, TypeError) as error:  # the form allows only good answers, but we don't depend on it
                print("The AI sent an answer we can't read, so we ask again:", error, flush=True)
            say = await self.move_to_next()
            output = {"type": "function_call_output", "call_id": event["item"]["call_id"], "output": json.dumps({"next": say}, ensure_ascii=False)}
            await self.model.send({"type": "response.item.create", "item": output})
            self.waiting_results = True
        elif event["type"] == "response.completed" and self.waiting_results:
            self.waiting_results = False
            await self.model.send({"type": "response.create"})
