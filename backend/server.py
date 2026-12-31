"""The backend. This file is the customer's side: request a quote, log in, film, send. Dave's side is owner.py.

Run: uv run --env-file .env backend/server.py
"""

import asyncio
import shutil
import time
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from pydantic import BaseModel, Field

import mail
import owner
import storage
from call import Call
from checklist import SUBJECTS
from login import LOGIN_SECONDS, OWNER, logins
from price import BUSINESS
from sample_jobs import add_sample_jobs
from saved_call import FILM, SavedCall, no_key

PORT = 8100
# Limits for one run of the backend, so an open address can't spend much: 6 calls of 3 minutes cost about $1.30
MAX_CALLS = 6
MAX_REQUESTS = 30
MAX_VIDEO = 90 * 1024 * 1024  # bytes
MAX_PICTURE = 200_000  # letters
VIDEO_TYPES = {"video/webm": ".webm", "video/mp4": ".mp4"}


class Counters:
    calls = 0
    requests = 0
    busy = False  # one call at a time


class QuoteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    phone: str = Field(default="", max_length=30)
    address: str = Field(default="", max_length=120)
    subject: Literal["tree", "plant"]


class Login(BaseModel):
    code: str


storage.prepare()
add_sample_jobs()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(owner.router)


@app.post("/requests")
def request_quote(body: QuoteRequest, request: Request):
    """The landing page. Saves the customer, and gives them a private link to their lobby. The email has the link and the code."""
    if Counters.requests >= MAX_REQUESTS:
        raise HTTPException(429, "Too many requests. Please call Dave.")
    Counters.requests += 1
    code = storage.add_request(**body.model_dump())
    name = BUSINESS["name"]
    # The code comes after #, so the browser never sends it in an address
    text = f"Hi {body.name}, this is your private link to film for {name}: {request.base_url}#{code}\n"
    text += f"On another device you can also type the code {code}. Both work for {storage.CODE_DAYS} days."
    return {"code": code, "emailed": mail.send(body.email, f"Your private link from {name}", text)}


@app.post("/login")
def login(body: Login, request: Request, response: Response):
    token = logins.enter(body.code)
    local = request.url.hostname in ("localhost", "127.0.0.1")
    response.set_cookie("login", token, max_age=LOGIN_SECONDS, httponly=True, samesite="strict", secure=not local)
    return describe(logins.who({"login": token}))


@app.get("/me")
def me(request: Request):
    """Lets the page continue after a reload without typing the code again."""
    who = logins.who(request.cookies)
    if who is None:
        raise HTTPException(401, "Not logged in.")
    return describe(who)


def describe(who):
    """What the page needs for the lobby and the checklist."""
    if who == OWNER:
        return {"owner": True}
    job = storage.load_request(who)
    items = [{key: item.get(key, False) for key in ("id", "name", "icon", "points", "spoken")} for item in SUBJECTS[job["subject"]]["items"]]
    return {"owner": False, "name": job["name"], "subject": job["subject"], "items": items, "sent": bool(job["sent_at"]), "example": no_key()}


@app.put("/video")
async def save_video(request: Request):
    """The customer's film, sent after the call."""
    job = logins.customer(request.cookies)
    kind = VIDEO_TYPES.get(request.headers.get("content-type", "").split(";")[0])
    if kind is None or job["sent_at"]:
        raise HTTPException(400, "This video can't be saved.")
    path, size = storage.videos() / f"{job['id']}{kind}", 0
    with path.open("wb") as file:
        async for part in request.stream():
            size += len(part)
            if size > MAX_VIDEO:
                file.close()
                path.unlink()
                raise HTTPException(413, "The video is too large.")
            file.write(part)
    storage.update_request(job["id"], video=path.name)


@app.post("/send")
def send_to_dave(request: Request):
    job = logins.customer(request.cookies)
    if no_key() and not job["video"]:
        shutil.copyfile(FILM, storage.videos() / f"{job['id']}.mp4")
        storage.update_request(job["id"], video=f"{job['id']}.mp4")
    elif not job["found"] and not job["video"]:  # a film alone is enough, for example when the AI failed
        raise HTTPException(409, "There is nothing to send yet.")
    storage.update_request(job["id"], sent_at=time.time())


@app.websocket("/call")
async def call(phone: WebSocket):
    """One live filming call. The phone sends its WebRTC offer, then a picture each time we ask for one."""
    await phone.accept()
    same_site = phone.headers.get("origin", "").split("//")[-1] == phone.headers.get("host")
    who = logins.who(phone.cookies) if same_site else None
    job = storage.load_request(who) if who not in (None, OWNER) else None
    if job is None:
        problem = "Please enter your code again."
    elif job["sent_at"]:
        problem = "You already sent this one to Dave."
    elif Counters.busy:
        problem = "Someone else is filming right now."
    elif Counters.calls >= MAX_CALLS:
        problem = "This demo has used all its calls."
    else:
        problem = None
    if job is None or problem:
        await phone.send_json({"problem": problem})
        await phone.close()
        return

    Counters.busy = True
    Counters.calls += 1
    try:
        start = await phone.receive_json()
        talk = (SavedCall if no_key() else Call)(job["subject"], start.get("language"), phone.send_json)
        running = asyncio.create_task(talk.run(start["offer"]))
        listening = asyncio.create_task(listen(phone, talk))
        await asyncio.wait([running, listening], return_when=asyncio.FIRST_COMPLETED)
        keep(job, talk.list)  # before the line closes, because the customer may tap Send at once
        if not running.done() and hasattr(talk, "model"):
            await talk.close()
            await asyncio.wait([running], timeout=10)
            keep(job, talk.list)  # the last answer can arrive while the call is closing
        running.cancel()
        listening.cancel()
        await asyncio.gather(running, listening, return_exceptions=True)
        if not running.cancelled() and (error := running.exception()):
            raise error
        await phone.send_json({"ended": True})
    except (WebSocketDisconnect, RuntimeError):
        print("The phone disconnected", flush=True)
    except OpenAIError as error:
        print("OpenAI refused the call:", error, flush=True)
        await phone.send_json({"problem": "The live model isn't available right now."})
    finally:
        Counters.busy = False


def keep(job, checklist):
    """Saves what the film showed. A call that found nothing doesn't replace an earlier one."""
    if checklist.found:
        score = int(checklist.score() + 0.5)
        storage.update_request(job["id"], found=checklist.found, answers=checklist.answers(), score=score)


async def listen(phone, talk):
    """The phone only sends pictures. Anything else means it is done, and so does a lost connection."""
    while True:
        message = await phone.receive_json()
        picture = message.get("picture", "")
        if not picture.startswith("data:image/jpeg;base64,") or len(picture) > MAX_PICTURE:
            return
        talk.pictures[message["id"]] = (picture, float(message["second"]))


if __name__ == "__main__":
    print(f"Dave's code: {logins.owner_code}", flush=True)
    app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "page", html=True))
    uvicorn.run(app, host="127.0.0.1", port=PORT, proxy_headers=True)
