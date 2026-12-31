"""The list of details a job needs, what was already collected, and the score. No AI here.

The items are questions of decision_table.json, and an answer counts only if the table lists it.
"""

import json
import pathlib

from questions import FACTORS

ITEMS = {item["id"]: item for item in json.loads(pathlib.Path(__file__).with_name("checklist.json").read_text())}
TRIES = 2  # how many times we come back to an item before leaving it to Dave


class Checklist:
    def __init__(self):
        self.found = {}  # item id -> {"answer": from the table, "seen": what the AI chose, "state": "ok" or "half", "note", "picture", "second"}
        self.tries = dict.fromkeys(ITEMS, 0)  # how many times each item was given up

    def save(self, item, answer, sure, note, picture=None, second=0):
        """Keeps one detail. A clear answer may replace an uncertain one, never the other way round."""
        if item not in ITEMS or answer not in FACTORS[item]["answers"]:
            return False
        if self.found.get(item, {}).get("state") == "ok":
            return False
        seen = answer
        if item == "wires" and answer == "None":  # a camera can't prove that there are no wires: the owner checks on site
            answer, sure = "Not sure", False
        if answer == "Not sure":
            sure = False
        elif not sure and answer != "Near or touching" and "Not sure" in FACTORS[item]["answers"]:
            answer = "Not sure"  # the table then counts the careful number of hours; wires that were seen always stay
        if ITEMS[item].get("spoken"):
            picture = None  # the customer said it, so a picture shows nothing
        state = "ok" if sure else "half"
        self.found[item] = {"answer": answer, "seen": seen, "state": state, "note": str(note)[:90], "picture": picture, "second": second}
        return True

    def answers(self):
        """What the price is calculated from."""
        return {item: found["answer"] for item, found in self.found.items()}

    def next(self):
        """The item to ask for now. One that didn't work waits behind the others. None when there is nothing left to try."""
        missing = [item for item in ITEMS.values() if item["id"] not in self.found and self.tries[item["id"]] < TRIES]
        return min(missing, key=lambda item: self.tries[item["id"]], default=None)

    def score(self):
        """Out of 100. An uncertain detail is worth half."""
        return sum(ITEMS[i]["points"] / (1 if f["state"] == "ok" else 2) for i, f in self.found.items())
