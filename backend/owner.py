"""Dave's side: the videos he got, the calculated price, his decision, and the quote that goes out."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

import mail
import storage
from checklist import SUBJECTS
from login import OWNER, logins
from pdf import draw_quote
from price import BUSINESS, price_options, price_range, questions_for, wires_are_cleared
from questions import FACTORS, keep_valid, warnings
from quote import quote_sections, wood_note, write_message


def only_owner(request: Request):
    if logins.who(request.cookies) != OWNER:
        raise HTTPException(401, "Only the owner can see this.")


def sent_job(number: int):
    job = storage.load_request(number)
    if job is None or job["sent_at"] is None:
        raise HTTPException(404, "This job doesn't exist.")
    return job


router = APIRouter(prefix="/jobs", dependencies=[Depends(only_owner)])


class Change(BaseModel):
    answers: dict[str, str] = {}
    utility_called: bool = False


class Approval(BaseModel):
    price: int = Field(gt=0)
    with_crane: bool


def view(job):
    """Everything Dave's page shows about one job."""
    subject = SUBJECTS[job["subject"]]
    shown = {name: job[name] for name in ("id", "name", "email", "phone", "address", "score", "found", "answers", "utility_called", "price")}
    shown |= {"thing": subject["thing"], "priced": subject["priced"], "has_video": bool(job["video"]), "real_mail": mail.is_real()}
    if not subject["priced"]:
        return shown | {"labels": {item["id"]: item["name"] for item in subject["items"]}, "options": [], "open": [], "range": None}
    answers = {"job": "Removal"} | job["answers"]
    asked = questions_for(answers)
    # The crane may stay open, because then he sees the price both ways
    unsure = [name for name in asked if name not in ("crane", "wires") and answers.get(name, "Not sure") == "Not sure"]
    return shown | {
        "labels": {name: FACTORS[name]["label"] for name in asked},
        "choices": {name: FACTORS[name]["answers"] for name in asked},
        "warnings": warnings(answers, job["utility_called"]),
        "range": price_range(job["found"]),
        "options": price_options(answers, BUSINESS["rates"]),
        "open": ([] if wires_are_cleared(answers, job["utility_called"]) else ["wires"]) + unsure,
    }


@router.get("")
def all_jobs():
    return [view(job) for job in storage.sent_requests()]


@router.get("/{number}/video")
def video(number: int):
    name = sent_job(number)["video"]
    if not name or not (storage.videos() / name).exists():
        raise HTTPException(404, "The video was deleted.")
    return FileResponse(storage.videos() / name)


@router.get("/{number}/quote.pdf")
def quote_file(number: int):
    job = sent_job(number)
    if not job["pdf"]:
        raise HTTPException(404, "No quote yet.")
    return Response(job["pdf"], media_type="application/pdf")


@router.post("/{number}")
def change(number: int, body: Change):
    """Dave corrects an answer. His word replaces what the film showed."""
    job = sent_job(number)
    if job["price"]:
        raise HTTPException(409, "The quote already went out.")
    storage.update_request(number, answers=keep_valid(job["answers"] | body.answers), utility_called=body.utility_called)
    return view(storage.load_request(number))


@router.post("/{number}/approve")
def approve(number: int, body: Approval):
    """Dave sets the price, and the quote goes to the customer by email."""
    job = sent_job(number)
    shown = view(job)
    option = next((option for option in shown["options"] if option["with_crane"] == body.with_crane), None)
    if job["price"] or option is None or shown["open"]:
        raise HTTPException(409, "Answer what is still open first.")
    answers = {"job": "Removal"} | job["answers"]
    sections = quote_sections(answers, "", body.price, body.with_crane, BUSINESS["rates"], option["price"])
    pdf = draw_quote(BUSINESS, str(number), date.today(), job, sections, body.price, wood_note(answers))
    mail.send(job["email"], f"Your quote from {BUSINESS['name']}", write_message(answers, "", body.price, body.with_crane, BUSINESS), pdf)
    storage.update_request(number, price=body.price, pdf=pdf)
    return view(storage.load_request(number))
