"""One customer, many companies: after signing in, a customer sees every request they sent, to any company, and the quotes that came back."""

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response

import limits
import logins
import mail
import storage
from owner import PRIVATE, Code, Email

router = APIRouter()


@router.post("/my/code")
def ask_for_code(body: Email, request: Request, background: BackgroundTasks):
    """Emails the customer a code. The answer is the same for an unknown email. A company's code opens only the request it was sent for."""
    limits.count_code(request, body.email)
    customer = storage.find_customer(body.email)
    if customer:
        code = logins.new_code("my", customer["id"])
        text = f"Hi {customer['name']}, your code is {code}. It works once, for 10 minutes."
        background.add_task(mail.send_code, customer["email"], "Your treez code", text, code)
    return {"real_mail": mail.is_real()}


@router.post("/my/login")
def login(body: Code, request: Request, response: Response):
    logins.enter("my", body.code, request, response)


@router.get("/my/requests")
def my_requests(request: Request):
    return [view(job) for job in storage.requests_of(logins.my(request))]


def view(job):
    """What the customer may see. The company's answers and its suggested price are not here."""
    business = storage.find_business(job["business"])
    state = "quote" if job["price"] else "sent" if job["sent_at"] else "open"
    return {
        "id": job["id"],
        "created_at": job["created_at"],
        "company": {key: business[key] for key in ("name", "owner", "phone")},
        "address": job["address"],
        "state": state,
        "price": job["price"],
        "taxed": bool(business["tax_percent"]),
        "code": job["code"] if state == "open" else None,  # opens the film page
    }


@router.get("/my/requests/{number}/quote.pdf")
def my_quote(number: int, request: Request):
    job = next((job for job in storage.requests_of(logins.my(request)) if job["id"] == number), None)
    if job is None or not job["pdf"]:
        raise HTTPException(404, "No quote yet.")
    return Response(job["pdf"], media_type="application/pdf", headers=PRIVATE)
