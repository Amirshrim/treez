"""The list of details a job needs, what was already collected, and the score. No AI here.

The items are questions of decision_table.json, and an answer counts only if the table lists it.
"""

import json
import pathlib

from questions import FACTORS

ITEMS = {item["id"]: item for item in json.loads(pathlib.Path(__file__).with_name("checklist.json").read_text())}
FILMED = {name: item for name, item in ITEMS.items() if not item.get("measured")}  # what the live guide collects; height.py does the rest
MOST_OTHER_THINGS = 5  # for each call, so a mistake of the AI can't flood the owner's page
TRIES = 2  # how many times we come back to an item before leaving it to the owner


def make_detail(item, answer, sure, note, picture=None, second=0):
    """One detail as we keep it. An unsure answer becomes "Not sure", so somebody has to decide it."""
    seen, clear = answer, sure
    if item == "wires" and answer == "None":  # a camera can't prove that there are no wires: the owner checks on site
        answer, sure = "Not sure", False
    if answer == "Not sure":
        sure = False
    elif not sure and answer != "Near or touching" and "Not sure" in FACTORS[item]["answers"]:
        answer = "Not sure"  # the table then counts the careful number of hours; wires that were seen always stay
    return {
        "answer": answer,
        "seen": seen,
        "clear": clear,
        "state": "ok" if sure else "half",
        "note": str(note)[:90],
        "picture": picture,
        "second": second,
    }


def answers_of(found):
    """What the price is calculated from."""
    return {item: detail["answer"] for item, detail in found.items()}


def score_of(found):
    """Out of 100. An uncertain detail is worth half."""
    return sum(ITEMS[item]["points"] / (1 if detail["state"] == "ok" else 2) for item, detail in found.items() if item in ITEMS)


class Checklist:
    def __init__(self):
        self.found = {}  # item id -> {"answer": from the table, "seen": what the AI chose, "clear": was it sure, "state": "ok" or "half", "note", "picture", "second"}
        self.other_things = []  # what the customer said that no item covers: {"note", "second"}. Only for the owner to read
        self.tries = dict.fromkeys(FILMED, 0)  # how many times each item was given up

    def save(self, item, answer, sure, note, picture=None, second=0):
        """Keeps one detail. A clear answer may replace an uncertain one, never the other way round."""
        if item not in FILMED or answer not in FACTORS[item]["answers"]:
            return False
        if self.found.get(item, {}).get("state") == "ok":
            return False
        if ITEMS[item].get("spoken"):
            picture = None  # the customer said it, so a picture shows nothing
        self.found[item] = make_detail(item, answer, sure, note, picture, second)
        return True

    def add_other_thing(self, note, second=0):
        """Keeps one sentence for the owner. It never changes the price or the score."""
        note = " ".join(str(note).split())[:120]
        known = [thing["note"].lower() for thing in self.other_things]
        if note and note.lower() not in known and len(known) < MOST_OTHER_THINGS:
            self.other_things.append({"note": note, "second": second})

    def answers(self):
        return answers_of(self.found)

    def next(self):
        """The item to ask for now. One that didn't work waits behind the others. None when there is nothing left to try."""
        missing = [item for item in FILMED.values() if item["id"] not in self.found and self.tries[item["id"]] < TRIES]
        return min(missing, key=lambda item: self.tries[item["id"]], default=None)

    def score(self):
        return score_of(self.found)
