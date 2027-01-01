"""Who is on the line. Nobody has a password: everyone logs in with a code from their email."""

import secrets
import time

from fastapi import HTTPException, Request, Response

import storage

LOGIN_SECONDS = 60 * 60
# Three kinds of login, each with its own cookie:
# "customer" opens one request, to film it. "my" opens all the requests of one customer. "owner" opens one company.
# A "signup" code opens nothing: it holds the details of a new company until its owner types it.
CODE_SECONDS = 10 * 60
MAX_WRONG_CODES = 10  # then nobody can log in until a restart


class Logins:
    """Kept in memory, so a restart logs everyone out."""

    def __init__(self):
        self.tokens = {}  # login token -> kind, who (request number, customer number or company link), and when it expires
        self.codes = {}  # code -> kind, who (or a new company's details), and when it expires. A request's own code is in the database
        self.wrong_codes = 0

    def new_code(self, kind, who):
        code = storage.new_code()
        self.codes[code] = (kind, who, time.time() + CODE_SECONDS)
        return code

    def waiting(self, kind):
        """How many codes of this kind were sent and can still be typed."""
        return sum(saved_kind == kind and time.time() < expires for saved_kind, _, expires in list(self.codes.values()))

    def check(self, code, *kinds):
        """Returns the kind of this code and who it belongs to, if it is one of these kinds."""
        if self.wrong_codes >= MAX_WRONG_CODES:
            raise HTTPException(429, "Too many wrong codes. Please call us.")
        code = code.strip().upper()
        if "customer" in kinds and (job := storage.request_by_code(code)):
            storage.keep_details(job)
            return "customer", job["id"]
        kind, who, expires = self.codes.get(code, (None, None, 0))
        if kind in kinds and time.time() < expires and self.codes.pop(code, None):  # works once
            return kind, who
        self.wrong_codes += 1
        raise HTTPException(401, "That code didn't match.")

    def enter(self, kind, code, request: Request, response: Response):
        """Checks a code and signs in."""
        _, who = self.check(code, kind)
        return self.sign_in(kind, who, request, response)

    def sign_in(self, kind, who, request: Request, response: Response):
        """Puts a login in the browser."""
        token = secrets.token_urlsafe(32)
        self.tokens[token] = (kind, who, time.time() + LOGIN_SECONDS)
        local = request.url.hostname in ("localhost", "127.0.0.1")
        response.set_cookie(kind, token, max_age=LOGIN_SECONDS, httponly=True, samesite="lax", secure=not local)
        return who

    def who(self, kind, cookies):
        saved_kind, who, expires = self.tokens.get(cookies.get(kind), (None, None, 0))
        return who if saved_kind == kind and time.time() < expires else None

    def customer(self, request: Request):
        """The one request that a customer opened with its code."""
        who = self.who("customer", request.cookies)
        if who is None:
            raise HTTPException(401, "Please enter your code again.")
        return storage.load_request(who)

    def my(self, request: Request):
        """The number of a customer who signed in to see all their requests."""
        who = self.who("my", request.cookies)
        if who is None:
            raise HTTPException(401, "Please sign in again.")
        return who

    def owner(self, request: Request):
        """The company of a logged-in owner."""
        who = self.who("owner", request.cookies)
        business = storage.find_business(who) if who else None
        if business is None:
            raise HTTPException(401, "Please sign in again.")
        return business


logins = Logins()
