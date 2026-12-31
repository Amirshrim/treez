"""Stands in for OpenAI's live model: speaks, and saves an item each time it was asked for one."""

import asyncio
import json
from types import SimpleNamespace as Thing


class FakeModel:
    def __init__(self):
        self.events, self.sent = asyncio.Queue(), []
        self.last_words = None  # an item that is still being saved when the call closes

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.events.get()

    def happen(self, type, **fields):
        self.events.put_nowait(Thing(type=type, **fields))

    def call_tool(self, item, answer="Seen", sure=True, note="note", moment=None):
        call = {
            "type": "function_call",
            "call_id": "c1",
            "arguments": json.dumps({"items": [{"item": item, "answer": answer, "sure": sure, "note": note}]}),
        }
        self.happen("response.event", event={"type": "response.output_item.done", "item": call}, delegation_id=moment)
        self.happen("response.event", event={"type": "response.completed"}, delegation_id=moment)

    async def send(self, event):
        self.sent.append(event)
        if event["type"] == "session.commentary.append":
            self.happen("session.output_transcript.delta", delta=event["content"])
        if event["type"] == "session.close":
            if self.last_words:
                self.call_tool(self.last_words)
            self.happen("session.closed", reason="close_requested", usage=Thing(seconds=12))


def fake_client(model, seen=None):
    """A replacement for AsyncOpenAI. `seen` collects the session settings."""

    async def create(session, transport):
        if seen is not None:
            seen.update(session)
        return Thing(session=Thing(id="live_1"), transport=Thing(sdp="answer to " + transport["sdp"][:5]))

    return lambda: Thing(live=Thing(create=create, sideband=Thing(connect=lambda session_id: model)))
