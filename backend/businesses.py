"""The tree companies that use treez. Each has its own page for customers, its own rates, and its own login.

A new company is a new entry in businesses.json. Its customers' page is /?company=<link>.
"""

import json
import os
from pathlib import Path

BUSINESSES = {business["link"]: business for business in json.loads(Path(__file__).with_name("businesses.json").read_text())}
FIRST = next(iter(BUSINESSES))  # whose page opens without a link

# For trying real emails: the first company's owner gets them at this address
if os.environ.get("OWNER_EMAIL"):
    BUSINESSES[FIRST]["email"] = os.environ["OWNER_EMAIL"]


def business_by_email(email):
    return next((business for business in BUSINESSES.values() if business["email"].lower() == email.strip().lower()), None)
