"""Who is on the line. Nobody has a password: everyone logs in with a code from their email.

Three kinds of login, each with its own cookie:
"customer" opens one request, to film it. "my" opens all the requests of one customer. "owner" opens one company.
A "signup" code opens nothing: it holds the details of a new company until its owner types it.
Codes and logins are in the database, so a new version of treez logs nobody out.
"""

import secrets

from fastapi import HTTPException, Request, Response

import limits
import storage

LOGIN_SECONDS = 60 * 60
CODE_SECONDS = 10 * 60


def new_code(kind, who):
    """A code to email. "who" is what it opens: a customer number, a company link, or a new company's details."""
    code = storage.new_code()
    storage.add_login(code, f"{kind} code", who, CODE_SECONDS)
    return code


def check(code, request: Request, *kinds):
    """Returns the kind of an emailed code and what it opens. A request's own code works for a week, and every other code works once."""
    limits.count("code tries", limits.visitor(request), "Too many tries. Please wait 15 minutes.")
    code = code.strip().upper()
    if "customer" in kinds and (job := storage.request_by_code(code)):
        storage.keep_details(job)
        return "customer", job["id"]
    for kind in kinds:
        who = storage.use_code(code, f"{kind} code")
        if who is not None:
            return kind, who
    raise HTTPException(401, "That code didn't match.")


def sign_in(kind, who, request: Request, response: Response):
    """Puts a login in the browser."""
    token = secrets.token_urlsafe(32)
    storage.add_login(token, kind, who, LOGIN_SECONDS)
    local = request.url.hostname in ("localhost", "127.0.0.1")
    response.set_cookie(kind, token, max_age=LOGIN_SECONDS, httponly=True, samesite="lax", secure=not local)


def enter(kind, code, request: Request, response: Response):
    """Checks a code and signs in."""
    _, who = check(code, request, kind)
    sign_in(kind, who, request, response)
    return who


def who_is(kind, cookies):
    return storage.find_login(cookies.get(kind), kind)


def customer(request: Request):
    """The one request that a customer opened with its code."""
    who = who_is("customer", request.cookies)
    if who is None:
        raise HTTPException(401, "Please enter your code again.")
    return storage.load_request(who)


def my(request: Request):
    """The number of a customer who signed in to see all their requests."""
    who = who_is("my", request.cookies)
    if who is None:
        raise HTTPException(401, "Please sign in again.")
    return who


def owner(request: Request):
    """The company of a logged-in owner."""
    who = who_is("owner", request.cookies)
    business = storage.find_business(who) if who else None
    if business is None:
        raise HTTPException(401, "Please sign in again.")
    return business
