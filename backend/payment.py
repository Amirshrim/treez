"""What a tree company pays for treez. This is a test: there is no card and no real money, so it runs without an account.

To take real money, a payment service confirms the payment before pay() opens the page.
"""

import time

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

import mail
import storage
from login import logins

FREE_DAYS = 30  # for every new company. With 0, a company pays before its first film
PRICE = 30  # dollars
PAID_DAYS = 30
RENEW_DAYS = 7  # a company can pay again in its last week, so a double tap never pays twice

router = APIRouter()


def is_open(business):
    """After its free or paid days the company can still sign in and see its jobs, but takes no new films."""
    return business["paid_until"] > time.time()


def must_be_open(business):
    """Stops a new film of a company whose days have ended."""
    if not is_open(business):
        raise HTTPException(403, f"{business['name']} isn't taking films right now. Please call {business['phone']}.")


def status(business):
    """What the page shows about the payment."""
    return {
        "name": business["name"],
        "link": business["link"],
        "open": is_open(business),
        "paid_until": business["paid_until"],
        "can_pay": business["paid_until"] < time.time() + RENEW_DAYS * storage.DAY,
        "price": PRICE,
        "days": PAID_DAYS,
    }


@router.get("/payment")
def payment(request: Request):
    return status(logins.owner(request))


@router.post("/payment")
def pay(request: Request, background: BackgroundTasks):
    """Opens the company's page for customers, or adds to the days it still has."""
    business = logins.owner(request)
    paid_until = max(business["paid_until"], time.time()) + PAID_DAYS * storage.DAY
    if not status(business)["can_pay"] or not storage.keep_payment(business["link"], business["paid_until"], paid_until):
        raise HTTPException(409, "You already paid. You can pay again in the last week.")
    text = f"Hi {business['owner']}, this was a test payment of ${PRICE}. No real money was taken.\n"
    text += f"Your page for customers is open for {PAID_DAYS} days: {request.base_url}?company={business['link']}"
    background.add_task(mail.send, business["email"], "Your treez payment", text)
    return status(business | {"paid_until": paid_until})
