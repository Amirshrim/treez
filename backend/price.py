"""Calculates the hours, the price and what to bring. Plain arithmetic, no AI."""

from itertools import product
from math import ceil, floor
from typing import Any

from questions import CHECKS, FACTORS, TABLE

HOURS_PER_DAY = 8  # assumption
WIDEST_RANGE = 3  # a range whose high end is more than 3 times the low end says nothing, so we don't show it


# Gives the hours behind each question: "size" is the tree itself, the rest is what the other answers add.
def hours_by_question(answers: dict[str, str], with_crane: bool) -> dict[str, float]:
    # On a removal, a check he didn't answer counts as "Not sure", so skipping never lowers the price.
    counted = dict(answers)
    if answers["job"] == "Removal":
        for name in CHECKS:
            if name not in counted:
                counted[name] = "Not sure"
    added = {name: FACTORS[name].get("add_hours", {}).get(answer, 0) for name, answer in counted.items()}

    if "drag" in added and "access" in added:  # both slow the same hauling, so only the larger one counts
        added["access" if added["drag"] >= added["access"] else "drag"] = 0
    if with_crane:  # the crane lifts pieces out, so there is no slow lowering
        added["under"] = 0

    tree_hours = TABLE["base_hours"][answers["job"]][answers.get("size", "Not sure")]
    return {"size": tree_hours, **{name: hours for name, hours in added.items() if hours}}


# Lists the equipment, without anything that another answer rules out.
def what_to_bring(answers: dict[str, str], with_crane: bool) -> list[str]:
    useful = dict(answers)
    # Nobody climbs weak wood, so there is no ladder or climbing gear.
    if answers.get("trunk") == "Rot, hollow or dead":
        useful.pop("size", None)
    # The loader for a long drag and the lift for a weak trunk can't get in.
    if answers.get("access") == "People only":
        useful.pop("drag", None)
        useful.pop("trunk", None)
    items = [FACTORS[name].get("bring", {}).get(answer) for name, answer in useful.items()]
    return [item for item in items if item] + (["Crane"] if with_crane else [])


# Calculates one full estimate, with or without a crane.
def estimate(answers: dict[str, str], rates: dict[str, int], with_crane: bool) -> dict[str, Any]:
    hours_by = hours_by_question(answers, with_crane)
    hours = sum(hours_by.values())
    extras = {name: rates[name] for name in ("stump", "haul") if answers.get(name) == "Yes"}
    if with_crane:
        extras["crane"] = rates["crane"]
    return {
        "with_crane": with_crane,
        "price": round(hours * rates["crew_hour"]) + sum(extras.values()),
        "hours": hours,
        "days": ceil(hours / HOURS_PER_DAY * 2) / 2,  # rounded up to half a day
        "hours_by_question": hours_by,
        "extras": extras,
        "bring": what_to_bring(answers, with_crane),
    }


# Checks if a price may go out: there are no wires, or the utility was called.
def wires_are_cleared(answers: dict[str, str], utility_called: bool) -> bool:
    return answers.get("wires") == "None" or utility_called


# Gives the estimates the owner can choose from. Unless he ruled out a crane, a removal gets both prices.
def price_options(answers: dict[str, str], rates: dict[str, int]) -> list[dict[str, Any]]:
    if answers["job"] == "Trim" or answers.get("crane") == "No":
        choices = [False]
    elif answers.get("crane") == "Yes":
        choices = [True, False]
    else:
        choices = [False, True]
    return [estimate(answers, rates, with_crane) for with_crane in choices]


# Lists the questions that matter for this job. On a trim, some count only when there is an answer.
def questions_for(answers: dict[str, str]) -> list[str]:
    return [name for name, factor in FACTORS.items() if answers["job"] == "Removal" or factor["on_a_trim"] == "ask" or name in answers]


# Uses the customer's guess of the height until the owner decides it, so both see prices for the same tree.
def with_guess(answers: dict[str, str], found: dict[str, dict[str, Any]]) -> dict[str, str]:
    guess = found.get("size", {}).get("guess")
    return answers | {"size": guess} if guess and answers.get("size", "Not sure") == "Not sure" else answers


# Gives the customer's first estimate: every open question once in its cheapest and once in its most expensive way.
# An unknown height can be any height, so the owner's first price is always inside. None when we know too little.
# A small tree's range leaves out a crane, because a crane often costs more than the rest of the job. The customer's page says so.
def price_range(found: dict[str, dict[str, Any]], rates: dict[str, int]) -> dict[str, Any] | None:
    answers = with_guess({name: item["answer"] for name, item in found.items()}, found)
    if "job" not in answers:
        return None
    possible = {}
    for name in questions_for(answers):
        if name != "crane":  # price_options already gives both prices of a crane
            known = answers.get(name, "Not sure")
            possible[name] = [answer for answer in FACTORS[name]["answers"] if answer != "Not sure"] if known == "Not sure" else [known]
    if answers.get("size") == "Not sure":  # measured, but between two groups. The owner's page starts with "Not sure"
        possible["size"] = [*found["size"]["groups"], "Not sure"]
    no_crane = answers.get("size") == "Up to 30 ft"
    if no_crane:
        possible["crane"] = ["No"]
    prices = [option["price"] for choice in product(*possible.values()) for option in price_options(dict(zip(possible, choice, strict=True)), rates)]
    low, high = floor(min(prices) / 100) * 100, ceil(max(prices) / 100) * 100
    if high > WIDEST_RANGE * low:
        return None
    size = found.get("size", {})
    return {
        "low": low,
        "high": high,
        "feet": size.get("feet"),
        "guess": size.get("guess"),
        "no_crane": no_crane and answers["job"] == "Removal",
        "wires": answers.get("wires") == "Near or touching",
    }
