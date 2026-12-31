"""Who is on the line. A customer logs in with the code from their email, Dave with a code that the backend prints."""

import secrets
import time

from fastapi import HTTPException

import storage

LOGIN_SECONDS = 60 * 60
MAX_WRONG_CODES = 10  # then nobody can log in until a restart
OWNER = "owner"


class Logins:
    """Kept in memory, so a restart logs everyone out."""

    def __init__(self):
        self.owner_code = storage.new_code()
        self.tokens = {}  # login token -> (request number or OWNER, when it expires)
        self.wrong_codes = 0

    def enter(self, code):
        """Returns a new login token for a good code."""
        if self.wrong_codes >= MAX_WRONG_CODES:
            raise HTTPException(429, "Too many wrong codes. Ask Dave for help.")
        code = code.strip().upper()
        request = None if code == self.owner_code else storage.request_by_code(code)
        if code != self.owner_code and request is None:
            self.wrong_codes += 1
            raise HTTPException(401, "That code didn't match.")
        token = secrets.token_urlsafe(32)
        self.tokens[token] = (request["id"] if request else OWNER, time.time() + LOGIN_SECONDS)
        return token

    def who(self, cookies):
        """A request number, OWNER, or None."""
        who, expires = self.tokens.get(cookies.get("login"), (None, 0))
        return who if time.time() < expires else None

    def customer(self, cookies):
        """The request of a logged-in customer."""
        who = self.who(cookies)
        if who in (None, OWNER):
            raise HTTPException(401, "Please enter your code again.")
        return storage.load_request(who)


logins = Logins()
