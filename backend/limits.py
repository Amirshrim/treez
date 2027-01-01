"""How much each visitor and each company may do, so nobody can block the others or spend too much on the AI.

Every use is a row in the database, so a restart doesn't start the count again.
"""

import os

from fastapi import HTTPException, Request

import storage

MINUTE, HOUR, DAY = 60, 60 * 60, 24 * 60 * 60
EVERYONE = "everyone"
# What is counted -> how many times, in how many seconds
LIMITS = {
    "code tries": (15, 15 * MINUTE),  # one visitor
    "codes asked": (15, HOUR),  # one visitor
    "codes emailed": (30, HOUR),  # to one address. More than one visitor can ask for, so nobody alone can lock an owner out
    "film's AI": (4, DAY),  # calls and checks of one request
    "company's AI": (10, DAY),  # calls and checked films of one company
    # All companies together. A call is up to 3 minutes, about 22 cents, so 20 are about $4.40 a day
    "all AI": (int(os.environ.get("AI_USES_A_DAY") or 20), DAY),
}


def visitor(request: Request):
    """The internet address of whoever is asking."""
    return request.client.host if request.client else "unknown"


def count(what, who, problem):
    """Counts one use, or stops with the problem when there were too many."""
    most, seconds = LIMITS[what]
    if not storage.add_use(what, who, most, seconds):
        raise HTTPException(429, problem)


def count_code(request: Request, email):
    """Before a code is emailed, so nobody can flood an inbox."""
    problem = "Too many codes. Please wait an hour."
    count("codes asked", visitor(request), problem)
    count("codes emailed", email.strip().lower(), problem)


def count_ai(company, number):
    """Before the AI is used for one request of a company."""
    count("film's AI", str(number), "This film has used all its tries with the AI for today.")
    count("company's AI", company, "This company has used all its AI films for today.")
    count("all AI", EVERYONE, "The AI has reached its limit for today.")
