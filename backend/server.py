"""The backend. This file is the customer's side: sign in, ask for a quote, film, send. The owner's side is owner.py.

Run: uv run --env-file .env backend/server.py
"""

import asyncio
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from pydantic import BaseModel, Field

import limits
import logins
import mail
import my_requests
import owner
import payment
import signup
import storage
import visit
from businesses import FIRST, add_example_businesses
from call import Call
from checklist import ITEMS, answers_of, score_of
from customers import User, details_of
from height import GROUPS, LOOKS_LIKE, Reading, guess_detail, height_detail, may_measure, measure
from price import price_range
from prompts import FILM_ALONE
from sample_jobs import add_sample_jobs
from saved_call import SavedCall, keep_sample_film, no_key
from uploads import MAX_PICTURE, PICTURE_START, receive_video

PORT = 8100
filming: set[int] = set()  # the requests in a call right now, so one request can't have two


class QuoteRequest(User):
    business: str = FIRST


class Measurement(BaseModel):
    readings: list[Reading] = Field(min_length=2, max_length=2)
    picture: str = Field(default="", max_length=MAX_PICTURE)


class Guess(BaseModel):
    height: str


@asynccontextmanager
async def cleaning(_app):
    """Cleans up every hour, for as long as the backend runs."""

    async def clean():
        while True:
            try:
                await run_in_threadpool(storage.clean_up)
            except (OSError, sqlite3.Error) as error:  # tries again in an hour
                print("The cleaning didn't finish:", error, flush=True)
            await asyncio.sleep(limits.HOUR)

    task = asyncio.create_task(clean())
    yield
    task.cancel()


storage.prepare()
add_example_businesses()
add_sample_jobs()
app = FastAPI(lifespan=cleaning, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(owner.router)
app.include_router(visit.router)
app.include_router(my_requests.router)
app.include_router(signup.router)
app.include_router(payment.router)


def find_business(link):
    business = storage.find_business(link)
    if business is None:
        raise HTTPException(404, "We don't know this company.")
    return business


@app.get("/company")
def company(link: str = FIRST):
    """Whose landing page this is, and if the company takes films now."""
    business = find_business(link)
    return {key: business[key] for key in ("link", "owner", "name", "phone")} | {"open": payment.is_open(business)}


@app.post("/user")
def user(body: User):
    """Tells the landing page if this email already has a user. It never says whose it is."""
    return {"known": storage.find_customer(body.email) is not None}


@app.post("/requests")
def request_quote(body: QuoteRequest, request: Request):
    """Opens a guided film for a customer, and emails the code that starts it. The code also makes a new email a new user."""
    business = find_business(body.business)
    payment.must_be_open(business)
    details = details_of(body)
    limits.count_code(request, body.email)
    code = storage.add_request(body.email, details, business["link"])["code"]
    # The code comes after #, so the browser never sends it in an address
    text = f"Your code for {business['name']} is {code}. It works for {storage.CODE_DAYS} days.\n"
    text += f"To film on another phone, open {request.base_url}film.html#{code}"
    delivered = mail.send(body.email, f"Your code from {business['name']}", text)
    if mail.is_real():
        if not delivered:
            raise HTTPException(502, "The email didn't go out. Check the address and try again.")
        return {"emailed": True}
    return {"emailed": False, "code": code}  # a demo without mail: the page shows what the email would say


@app.post("/login")
def login(body: owner.Code, request: Request, response: Response):
    return describe(logins.enter("customer", body.code, request, response))


@app.get("/me")
def me(request: Request):
    """Lets the page continue after a reload without typing the code again."""
    return describe(logins.customer(request)["id"])


def describe(number):
    """What the page needs for the lobby and the checklist."""
    job = storage.load_request(number)
    items = [{key: item.get(key, False) for key in ("id", "name", "icon", "points", "spoken", "measured")} for item in ITEMS.values()]
    return {
        "name": job["name"],
        "company": company(job["business"]),
        "items": items,
        "heights": LOOKS_LIKE,
        "sent": bool(job["sent_at"]),
        "example": no_key(),
    }


@app.put("/video")
async def save_video(request: Request):
    """The customer's film, sent after the call."""
    job = logins.customer(request)
    if job["sent_at"]:
        raise HTTPException(409, "You already sent this one.")
    await receive_video(request, job["id"])


@app.post("/height")
def save_height(body: Measurement, request: Request):
    """The customer measured the tree after the film. Returns the new score and price range, or why to measure again."""
    job = logins.customer(request)
    if job["sent_at"] or not may_measure(job["found"]):
        raise HTTPException(409, "This tree shouldn't be measured from close by.")
    result = measure(body.readings)
    if isinstance(result, str):
        return {"again": result}
    picture = body.picture if body.picture.startswith(PICTURE_START) else None
    return keep_height(job, height_detail(*result, picture))


@app.post("/height/guess")
def guess_height(body: Guess, request: Request):
    """The height by eye, when it wasn't measured. It never replaces a measured one."""
    job = logins.customer(request)
    if body.height not in GROUPS:
        raise HTTPException(422, "Please choose one of the heights.")
    if job["sent_at"] or "feet" in job["found"].get("size", {}):
        raise HTTPException(409, "We already have the height.")
    return keep_height(job, guess_detail(body.height))


def keep_height(job, detail):
    """Saves the height, and returns what it changes on the customer's page."""
    found = job["found"] | {"size": detail}
    score = int(score_of(found) + 0.5)
    storage.update_request(job["id"], found=found, answers=answers_of(found), score=score)
    return {"found": detail, "score": score, "range": price_range(found, find_business(job["business"])["rates"])}


@app.post("/send")
def send_to_owner(request: Request):
    job = logins.customer(request)
    if no_key() and not job["video"]:
        keep_sample_film(job["id"])
    elif not job["found"] and not job["video"]:  # a film alone is enough, for example when the AI failed
        raise HTTPException(409, "There is nothing to send yet.")
    if job["sent_at"]:
        raise HTTPException(409, "You already sent this one.")
    storage.update_request(job["id"], sent_at=time.time())
    owner.tell_owner(job["id"], str(request.base_url))


@app.websocket("/call")
async def call(phone: WebSocket):
    """One live filming call. The phone sends its WebRTC offer, then a picture each time we ask for one."""
    await phone.accept()
    same_site = phone.headers.get("origin", "").split("//")[-1] == phone.headers.get("host")
    who = logins.who_is("customer", phone.cookies) if same_site else None
    job = storage.load_request(who) if who is not None else None
    problem: str | None
    if job is None:
        problem = "Please enter your code again."
    elif job["sent_at"]:
        problem = "You already sent this one."
    elif job["id"] in filming:
        problem = "This film is being made on another phone right now."
    else:
        problem = None
    if job is None or problem:
        await phone.send_json({"problem": problem})
        await phone.close()
        return

    filming.add(job["id"])
    try:
        start = await phone.receive_json()
        talk = (SavedCall if no_key() else Call)(start.get("language"), phone.send_json, find_business(job["business"]))
        if not no_key() and (used_up := ai_problem(job)):
            print("A film without the guide:", used_up, flush=True)
            await phone.send_json({"alone": FILM_ALONE[talk.language]})
            return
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
        await phone.send_json({"alone": FILM_ALONE[talk.language]})
    finally:
        filming.remove(job["id"])


def ai_problem(job) -> str | None:
    """Counts one call, or returns why there are no more today."""
    try:
        limits.count_ai(job["business"], job["id"])
        return None
    except HTTPException as refused:
        return refused.detail


def keep(job, checklist):
    """Saves what the film showed. A call that found nothing doesn't replace an earlier one."""
    if checklist.found:
        score = int(checklist.score() + 0.5)
        storage.update_request(job["id"], found=checklist.found, answers=checklist.answers(), score=score)
    known = job["other_things"]  # from an earlier call. They stay, because she may not say them again
    if new := [thing for thing in checklist.other_things if thing["note"] not in [old["note"] for old in known]]:
        storage.update_request(job["id"], other_things=known + new)


async def listen(phone, talk):
    """The phone only sends pictures. Anything else means it is done, and so does a lost connection."""
    while True:
        message = await phone.receive_json()
        picture = message.get("picture", "")
        if not picture.startswith(PICTURE_START) or len(picture) > MAX_PICTURE:
            return
        talk.pictures[message["id"]] = (picture, float(message["second"]))


if __name__ == "__main__":
    app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "page", html=True))
    uvicorn.run(app, host="127.0.0.1", port=PORT, proxy_headers=True)
