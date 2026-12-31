"""The owner's side: signing in, the films they got, the suggested price, their decision, and the quote that goes out."""

from datetime import date

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import mail
import storage
from businesses import BUSINESSES, business_by_email
from height import Reading, height_detail, measure
from login import logins
from pdf import draw_quote
from price import price_options, questions_for, wires_are_cleared
from questions import FACTORS, keep_valid, warnings
from quote import quote_sections, wood_note, write_message, write_owner_message
from saved_call import no_key

router = APIRouter()


class Email(BaseModel):
    email: str = Field(max_length=120)


class Code(BaseModel):
    code: str


class Change(BaseModel):
    answers: dict[str, str] = {}
    utility_called: bool = False


class Approval(BaseModel):
    price: int = Field(gt=0)
    with_crane: bool


@router.post("/owner/code")
def ask_for_code(body: Email):
    """Emails the owner a code. The answer is the same for an unknown email, so nobody can find out who uses treez."""
    business = business_by_email(body.email)
    if business:
        code = logins.new_owner_code(business["link"])
        mail.send(business["email"], "Your treez code", f"Hi {business['owner']}, your code is {code}. It works once, for 10 minutes.")
        if not mail.is_real():  # never on the page: the owner's list has other people's films
            print(f"Code for {business['email']}: {code}", flush=True)
    return {"real_mail": mail.is_real()}


@router.post("/owner/login")
def login(body: Code, request: Request, response: Response):
    logins.enter("owner", body.code, request, response)


def sent_job(number: int, business):
    """One of this company's jobs. Another company's job looks like one that doesn't exist."""
    job = storage.load_request(number)
    if job is None or job["sent_at"] is None or job["business"] != business["link"]:
        raise HTTPException(404, "This job doesn't exist.")
    return job


def view(job):
    """Everything the owner's page shows about one job."""
    rates = BUSINESSES[job["business"]]["rates"]
    shown = {name: job[name] for name in ("id", "name", "email", "phone", "address", "found", "answers", "utility_called", "price", "visit")}
    answers = {"job": "Removal"} | job["answers"]
    asked = questions_for(answers)
    # The crane may stay open, because then he sees the price both ways
    unsure = [name for name in asked if name not in ("crane", "wires") and job["answers"].get(name, "Not sure") == "Not sure"]
    still_open = ([] if wires_are_cleared(answers, job["utility_called"]) else ["wires"]) + unsure
    # At the customer's house the price waits for every answer, so nobody says a number too early (T2 06:39)
    hidden = bool(job["visit"] and still_open)
    return shown | {
        "price_hidden": hidden,
        "has_video": bool(job["video"]),
        "real_mail": mail.is_real(),
        "labels": {name: FACTORS[name]["label"] for name in asked},
        "choices": {name: FACTORS[name]["answers"] for name in asked},
        "warnings": warnings(answers, job["utility_called"]),
        "options": [] if hidden else price_options(answers, rates),
        "open": still_open,
    }


def tell_owner(number: int, site: str):
    """The message after each film: the suggested price, what it is based on, and a link to approve, edit or call."""
    job = storage.load_request(number)
    business = BUSINESSES[job["business"]]
    mail.send(business["email"], f"New film from {job['name']}", write_owner_message(view(job), business["owner"], f"{site}owner.html#{number}"))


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
    jobs = [view(job) for job in storage.sent_requests(business["link"])]
    return {"owner": business["owner"], "company": business["name"], "link": business["link"], "jobs": jobs, "example": no_key()}


@router.get("/jobs/{number}/video")
def video(number: int, request: Request):
    name = sent_job(number, logins.owner(request))["video"]
    if not name or not (storage.videos() / name).exists():
        raise HTTPException(404, "The video was deleted.")
    return FileResponse(storage.videos() / name)


@router.get("/jobs/{number}/quote.pdf")
def quote_file(number: int, request: Request):
    job = sent_job(number, logins.owner(request))
    if not job["pdf"]:
        raise HTTPException(404, "No quote yet.")
    return Response(job["pdf"], media_type="application/pdf")


@router.post("/jobs/{number}")
def change(number: int, body: Change, request: Request):
    """The owner corrects an answer. Their word replaces what the film showed."""
    job = sent_job(number, logins.owner(request))
    if job["price"]:
        raise HTTPException(409, "The quote already went out.")
    storage.update_request(number, answers=keep_valid(job["answers"] | body.answers), utility_called=body.utility_called)
    return view(storage.load_request(number))


@router.post("/jobs/{number}/approve")
def approve(number: int, body: Approval, request: Request):
    """The owner sets the price, and the quote goes to the customer by email."""
    business = logins.owner(request)
    job = sent_job(number, business)
    shown = view(job)
    option = next((option for option in shown["options"] if option["with_crane"] == body.with_crane), None)
    if job["price"] or option is None or shown["open"]:
        raise HTTPException(409, "Answer what is still open first.")
    answers = {"job": "Removal"} | job["answers"]
    sections = quote_sections(answers, body.price, body.with_crane, business["rates"], option["price"])
    pdf = draw_quote(business, str(number), date.today(), job, sections, body.price, wood_note(answers))
    delivered = mail.send(job["email"], f"Your quote from {business['name']}", write_message(answers, body.price, body.with_crane, business), pdf)
    if mail.is_real() and not delivered:
        raise HTTPException(502, "The email didn't go out. Try again in a moment.")
    storage.update_request(number, price=body.price, pdf=pdf)
    return view(storage.load_request(number))
