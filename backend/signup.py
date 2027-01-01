"""A tree company signs up by itself: its details and rates, then a code from its email. Paying is in payment.py."""

import re
import time
import unicodedata

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import BaseModel, Field

import mail
import owner
import storage
from login import logins
from payment import FREE_DAYS, PAID_DAYS, PRICE, status

MAX_WAITING = 100  # sign-ups waiting for their code at one time, so nobody can send endless emails
# What every new company starts with
VALID_DAYS = 30
TERMS = "Payment is due when the work is done."

router = APIRouter()


class Rates(BaseModel):
    """In whole dollars, as price.py uses them."""

    crew_hour: int = Field(gt=0, le=10_000)
    crane: int = Field(gt=0, le=100_000)
    stump: int = Field(gt=0, le=100_000)
    haul: int = Field(gt=0, le=100_000)


class Prices(BaseModel):
    rates: Rates
    tax_percent: float = Field(ge=0, le=30)


class NewBusiness(Prices):
    name: str = Field(max_length=60)
    owner: str = Field(max_length=40)
    phone: str = Field(max_length=30)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)


@router.get("/signup")
def offer():
    """What the page says before a company types anything."""
    return {"free_days": FREE_DAYS, "price": PRICE, "days": PAID_DAYS}


@router.post("/signup")
def sign_up(body: NewBusiness, background: BackgroundTasks):
    """Emails a code. The company is saved only when the code comes back, so nobody can take someone else's email."""
    details = body.model_dump()
    for key in ("name", "owner", "phone"):
        details[key] = " ".join(details[key].split())  # on one line, for the emails
        if not details[key]:
            raise HTTPException(422, "Please fill in the names and the phone.")
    if storage.find_business_by_email(body.email):
        return owner.ask_for_code(owner.Email(email=body.email), background)  # its usual code, and the page doesn't say that we know it
    if logins.waiting("signup") >= MAX_WAITING:
        raise HTTPException(429, "Too many companies are signing up right now. Try again in a few minutes.")
    code = logins.new_code("signup", details)
    # Without the typed name, because anyone can type any words and any email here
    text = f"Your code is {code}. It works once, for 10 minutes."
    background.add_task(mail.send_code, body.email, "Your treez code", text, code)
    if mail.is_real():
        return {"real_mail": True}
    return {"real_mail": False, "code": code}  # safe to show: a new company has no films yet


@router.post("/signup/confirm")
def confirm(body: owner.Code, request: Request, response: Response):
    """Saves a new company and signs it in. A company we know typed its usual code, so it only signs in."""
    kind, who = logins.check(body.code, "signup", "owner")
    link = open_business(who) if kind == "signup" else who
    logins.sign_in("owner", link, request, response)
    return status(storage.find_business(link))


def open_business(details):
    """Saves a company under a link made from its name, such as green-oak, or green-oak-2 when that one is in use."""
    plain = unicodedata.normalize("NFKD", details["name"]).encode("ascii", "ignore").decode().lower().replace("'", "")
    link = re.sub("[^a-z0-9]+", "-", plain)[:40].strip("-") or "company"  # a name in Hebrew has no English letters
    start = {"valid_days": VALID_DAYS, "terms": TERMS, "paid_until": time.time() + FREE_DAYS * storage.DAY}
    for number in range(1, 1000):
        mine = link if number == 1 else f"{link}-{number}"
        if storage.find_business_by_email(details["email"]):  # it signed up twice. One email gets one company, and one free month
            raise HTTPException(409, "This email already has a company. Please sign in.")
        try:
            storage.add_business(details | start | {"link": mine})
            return mine
        except storage.Taken:
            continue
    raise HTTPException(409, "Please choose another company name.")


@router.get("/rates")
def rates(request: Request):
    business = logins.owner(request)
    return {key: business[key] for key in ("rates", "tax_percent")}


@router.post("/rates")
def change_rates(body: Prices, request: Request):
    """New rates count for every quote that hasn't gone out yet."""
    storage.update_business(logins.owner(request)["link"], **body.model_dump())
    return body
