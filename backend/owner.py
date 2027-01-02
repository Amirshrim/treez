"""The owner's side: signing in, the films they got, the suggested price, their decision, and the quote that goes out."""

from base64 import b64decode
from datetime import date

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import limits
import logins
import mail
import storage
from height import Reading, height_detail, measure
from pdf import draw_quote
from price import price_options, questions_for, with_guess
from questions import FACTORS, keep_valid
from quote import quote_sections, wood_note, write_message, write_owner_message
from saved_call import no_key
from uploads import PICTURE_START

router = APIRouter()
PRIVATE = {"Cache-Control": "no-store"}  # the browser asks us again each time, so a film or a quote can't outlive the login


class Email(BaseModel):
    email: str = Field(max_length=120)


class Code(BaseModel):
    code: str


class Change(BaseModel):
    answers: dict[str, str] = {}


class Rates(BaseModel):
    """In whole dollars, as price.py uses them."""

    crew_hour: int = Field(gt=0, le=10_000)
    crane: int = Field(gt=0, le=100_000)
    stump: int = Field(gt=0, le=100_000)
    haul: int = Field(gt=0, le=100_000)


class Approval(BaseModel):
    price: int = Field(gt=0)
    with_crane: bool


@router.post("/owner/code")
def ask_for_code(body: Email, request: Request, background: BackgroundTasks):
    """Emails the owner a code. The answer is the same for an unknown email, and the email goes out after it, so nobody can find out who uses treez."""
    limits.count_code(request, body.email)
    business = storage.find_business_by_email(body.email)
    if business:
        code = logins.new_code("owner", business["link"])
        text = f"Hi {business['owner']}, your code is {code}. It works once, for 10 minutes."
        background.add_task(mail.send_code, business["email"], "Your treez code", text, code)
    return {"real_mail": mail.is_real()}


@router.post("/owner/login")
def login(body: Code, request: Request, response: Response):
    logins.enter("owner", body.code, request, response)


def sent_job(number: int, business):
    """One of this company's jobs. Another company's job looks like one that doesn't exist."""
    job = storage.sent_request(number, business["link"])
    if job is None:
        raise HTTPException(404, "This job doesn't exist.")
    return job


def view(job, business):
    """Everything the owner's page shows about one job."""
    shown = {name: job[name] for name in ("id", "name", "email", "phone", "address", "found", "answers", "other_things", "price", "visit")}
    answers = {"job": "Removal"} | keep_valid(job["answers"])  # an answer from an older table doesn't count
    asked = questions_for(answers)
    # The crane may stay open, because then he sees the price both ways
    still_open = [name for name in asked if name != "crane" and answers.get(name, "Not sure") == "Not sure"]
    # At the customer's house the price waits for every answer, so nobody says a number too early (T2 06:39)
    hidden = bool(job["visit"] and still_open)
    return shown | {
        "price_hidden": hidden,
        "has_video": bool(job["video"]),
        "real_mail": mail.is_real(),
        "labels": {name: FACTORS[name]["label"] for name in asked},
        "choices": {name: FACTORS[name]["answers"] for name in asked},
        "options": [] if hidden else price_options(with_guess(answers, job["found"]), business["rates"]),
        "open": still_open,
    }


def tell_owner(number: int, site: str):
    """The message after each film: the suggested price, what it is based on, and a link to approve, edit or call."""
    job = storage.load_request(number)
    business = storage.find_business(job["business"])
    mail.send(
        business["email"], f"New film from {job['name']}", write_owner_message(view(job, business), business["owner"], f"{site}owner.html#{number}")
    )


@router.post("/owner/height")
def try_height(readings: list[Reading], request: Request):
    """The owner measures a tree, or something of a known height to see how exact it is. Nothing is saved."""
    logins.owner(request)
    result = measure(readings)
    if isinstance(result, str):
        return {"again": result}
    return {key: height_detail(*result)[key] for key in ("feet", "groups")}


@router.get("/jobs")
def all_jobs(request: Request):
    business = logins.owner(request)
    jobs = [view(job, business) for job in storage.sent_requests(business["link"])]
    return {key: business[key] for key in ("owner", "name", "link", "rates")} | {"jobs": jobs, "example": no_key()}


@router.post("/rates")
def change_rates(body: Rates, request: Request):
    """New rates count for every quote that hasn't gone out yet."""
    storage.update_business(logins.owner(request)["link"], rates=body.model_dump())
    return body


@router.get("/jobs/{number}/video")
def video(number: int, request: Request):
    name = sent_job(number, logins.owner(request))["video"]
    if not name or not (storage.videos() / name).exists():
        raise HTTPException(404, "The video was deleted.")
    return FileResponse(storage.videos() / name, headers=PRIVATE)


@router.get("/jobs/{number}/pictures/{item}")
def picture(number: int, item: str, request: Request):
    """What the customer filmed, for one answer."""
    saved = storage.find_picture(sent_job(number, logins.owner(request))["id"], item)
    if saved is None:
        raise HTTPException(404, "There is no picture.")
    return Response(b64decode(saved.removeprefix(PICTURE_START)), media_type="image/jpeg", headers=PRIVATE)


@router.get("/jobs/{number}/quote.pdf")
def quote_file(number: int, request: Request):
    job = sent_job(number, logins.owner(request))
    if not job["pdf"]:
        raise HTTPException(404, "No quote yet.")
    return Response(job["pdf"], media_type="application/pdf", headers=PRIVATE)


@router.post("/jobs/{number}")
def change(number: int, body: Change, request: Request):
    """The owner corrects an answer. Their word replaces what the film showed."""
    business = logins.owner(request)
    job = sent_job(number, business)
    if job["price"]:
        raise HTTPException(409, "The quote already went out.")
    storage.update_request(number, answers=keep_valid(job["answers"] | body.answers))
    return view(sent_job(number, business), business)


@router.post("/jobs/{number}/approve")
def approve(number: int, body: Approval, request: Request):
    """The owner sets the price, and the quote goes to the customer by email."""
    business = logins.owner(request)
    job = sent_job(number, business)
    shown = view(job, business)
    option = next((option for option in shown["options"] if option["with_crane"] == body.with_crane), None)
    if job["price"] or option is None or shown["open"]:
        raise HTTPException(409, "Answer what is still open first.")
    answers = {"job": "Removal"} | job["answers"]
    sections = quote_sections(answers, body.price, body.with_crane, business["rates"], option["price"])
    pdf = draw_quote(business, str(job["quote_number"]), date.today(), job, sections, body.price, wood_note(answers))
    if not storage.keep_quote(number, body.price, pdf):
        raise HTTPException(409, "The quote already went out.")
    delivered = mail.send(job["email"], f"Your quote from {business['name']}", write_message(answers, body.price, body.with_crane, business), pdf)
    if mail.is_real() and not delivered:
        storage.update_request(number, price=None, pdf=None)
        raise HTTPException(502, "The email didn't go out. Try again in a moment.")
    return view(sent_job(number, business), business)
