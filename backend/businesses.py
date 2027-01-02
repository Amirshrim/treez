"""The tree companies, from businesses.json. To add one, edit that file and start treez again.

The rates in the file are only the first ones. From then on the owner changes them on his page, and the database keeps them.
"""

import json
import os
from pathlib import Path

import storage

BUSINESSES = json.loads(Path(__file__).with_name("businesses.json").read_text())
FIRST = BUSINESSES[0]["link"]  # whose page opens without a link
PAID_UNTIL = 4102444800  # the year 2100. Only for a rollback to v30, where a company had to pay


def save_businesses():
    for business in BUSINESSES:
        if business["link"] == FIRST and os.environ.get("OWNER_EMAIL"):  # for trying real emails: this owner gets them at this address
            business = business | {"email": os.environ["OWNER_EMAIL"]}
        if storage.find_business(business["link"]):
            storage.update_business(**{key: value for key, value in business.items() if key != "rates"})
        else:
            storage.add_business(business | {"paid_until": PAID_UNTIL})
