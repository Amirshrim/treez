"""Who is on the line. Nobody has a password: a customer and an owner each log in with a code from their email."""

import secrets
import time

from fastapi import HTTPException, Request, Response

import storage
from businesses import BUSINESSES

LOGIN_SECONDS = 60 * 60
OWNER_CODE_SECONDS = 10 * 60
MAX_WRONG_CODES = 10  # then nobody can log in until a restart


class Logins:
    """Kept in memory, so a restart logs everyone out."""

    def __init__(self):
        self.tokens = {}  # login token -> ("customer", request number) or ("owner", company link), and when it expires
        self.owner_codes = {}  # code -> company link, and when it expires
        self.wrong_codes = 0

    def new_owner_code(self, link):
        code = storage.new_code()
        self.owner_codes[code] = (link, time.time() + OWNER_CODE_SECONDS)
        return code

    def enter(self, kind, code, request: Request, response: Response):
        """Checks a code and puts a login in the browser. A customer and an owner have separate ones."""
        if self.wrong_codes >= MAX_WRONG_CODES:
            raise HTTPException(429, "Too many wrong codes. Please call us.")
        code = code.strip().upper()
        if kind == "owner":
            who, expires = self.owner_codes.pop(code, (None, 0))  # works once
            who = who if time.time() < expires else None
        else:
            job = storage.request_by_code(code)
            who = job and job["id"]
        if who is None:
            self.wrong_codes += 1
            raise HTTPException(401, "That code didn't match.")
        token = secrets.token_urlsafe(32)
        self.tokens[token] = (kind, who, time.time() + LOGIN_SECONDS)
        local = request.url.hostname in ("localhost", "127.0.0.1")
        response.set_cookie(kind, token, max_age=LOGIN_SECONDS, httponly=True, samesite="lax", secure=not local)
        return who

    def who(self, kind, cookies):
        """A request number for a customer, a company link for an owner, or None."""
        saved_kind, who, expires = self.tokens.get(cookies.get(kind), (None, None, 0))
        return who if saved_kind == kind and time.time() < expires else None

    def customer(self, request: Request):
        """The request of a logged-in customer."""
        who = self.who("customer", request.cookies)
        if who is None:
            raise HTTPException(401, "Please enter your code again.")
        return storage.load_request(who)

    def owner(self, request: Request):
        """The company of a logged-in owner."""
        who = self.who("owner", request.cookies)
        if who is None:
            raise HTTPException(401, "Please sign in again.")
        return BUSINESSES[who]


logins = Logins()
