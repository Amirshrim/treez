"""A visit: the owner or a salesperson films at the customer's house, without a guide. An agent checks the film against the table.

If the agent fails, they record their voice into the same table. If that fails too, they answer on the page.
The price stays hidden until every question is answered, see view() in owner.py.
"""

import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import storage
from customers import User, typed_details
from film_check import MAX_AUDIO, CheckFailed, Picture, check, listen
from login import logins
from owner import sent_job, view
from payment import must_be_open
from saved_call import keep_sample_film, no_key
from uploads import MAX_PICTURE, PICTURE_START, receive_video

MAX_CHECKS = 20  # in one run of the backend, so an open address can't spend much
router = APIRouter()


class Pictures(BaseModel):
    pictures: list[Picture] = Field(max_length=45)


class Counters:
    checks = 0


@router.post("/visits")
def start(body: User, request: Request):
    """Opens a job for a customer. It is on the company's list at once, so nothing is lost if the phone dies.

    The details are always typed: we never fill them from what the customer gave another company.
    """
    business = logins.owner(request)
    must_be_open(business)
    job = storage.add_request(body.email, typed_details(body), business["link"], visit=True)
    storage.update_request(job["id"], sent_at=time.time())
    return {"number": job["id"]}


def open_visit(number: int, request: Request):
    """Returns the job and its company."""
    business = logins.owner(request)
    job = sent_job(number, business)
    if not job["visit"] or job["price"]:
        raise HTTPException(409, "This job can't be filmed.")
    return job, business


def count_check():
    if Counters.checks >= MAX_CHECKS:
        raise HTTPException(429, "This demo has used all its checks. Please answer on the page.")
    Counters.checks += 1


def save(job, business, found):
    """Fills what is still open. An answer that was already given on the page stays."""
    given = {name: answer for name, answer in job["answers"].items() if answer != "Not sure"}
    answers = {name: detail["answer"] for name, detail in found.items()}
    storage.update_request(job["id"], found=job["found"] | found, answers=answers | given)
    return view(sent_job(job["id"], business), business)


@router.put("/visits/{number}/film")
async def film(number: int, request: Request):
    open_visit(number, request)
    await receive_video(request, number)


@router.post("/visits/{number}/check")
def check_film(number: int, body: Pictures, request: Request):
    """The agent looks at the pictures and listens to the film."""
    job, business = open_visit(number, request)
    count_check()
    if no_key():
        keep_sample_film(number)
    pictures = [one for one in body.pictures if one.picture.startswith(PICTURE_START) and len(one.picture) <= MAX_PICTURE]
    try:
        words = listen(job["video"], (storage.videos() / job["video"]).read_bytes()) if job["video"] else ""
    except CheckFailed as problem:  # the pictures can still answer a lot
        print("The film's sound wasn't read:", problem, flush=True)
        words = ""
    try:
        return save(job, business, check(words, pictures))
    except CheckFailed as problem:
        raise HTTPException(502, str(problem)) from problem


@router.post("/visits/{number}/voice")
async def voice(number: int, request: Request):
    """A voice recording instead of the film, as in Second Look."""
    job, business = open_visit(number, request)
    count_check()
    recording = b""
    async for part in request.stream():
        recording += part
        if len(recording) > MAX_AUDIO:
            raise HTTPException(413, "The recording is too long.")
    ending = "webm" if "webm" in request.headers.get("content-type", "") else "mp4"
    try:
        words = await run_in_threadpool(listen, f"voice.{ending}", recording)
        return save(job, business, await run_in_threadpool(check, words, []))
    except CheckFailed as problem:
        raise HTTPException(502, str(problem)) from problem
