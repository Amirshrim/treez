"""The two example companies, so that treez has something to show at the first start. All companies are in the database."""

import json
import os
from pathlib import Path

import storage

EXAMPLES = json.loads(Path(__file__).with_name("businesses.json").read_text())
FIRST = EXAMPLES[0]["link"]  # whose page opens without a link
FAR = 4102444800  # the year 2100: the examples never have to pay


def add_example_businesses():
    for business in EXAMPLES:
        if storage.find_business(business["link"]) is None:
            storage.add_business(business | {"paid_until": FAR})
    if os.environ.get("OWNER_EMAIL"):  # for trying real emails: the first company's owner gets them at this address
        storage.update_business(FIRST, email=os.environ["OWNER_EMAIL"])
