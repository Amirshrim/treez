"""Calculates a tree's height from steps and the phone's tilt. Plain geometry, no AI.

The customer walks away from the trunk, counts steps, and aims the phone at the base and at the top. They do it twice.
If that isn't safe or doesn't work, they choose a height by eye, and the owner checks it.
"""

from itertools import pairwise
from math import radians, tan

from pydantic import BaseModel, Field

FEET_PER_STEP = 2.5  # assumption: a normal step of an adult
ERROR = 0.15  # GLOBE's students, who measured trees with steps and tilt, were 14 to 15% off
TOO_STEEP = 60  # degrees: closer to the tree, a small slip of the hand changes the height a lot
TOO_DIFFERENT = 0.25  # two results further apart than this can't both be right
GROUPS = {"Up to 30 ft": (0, 30), "30 to 60 ft": (30, 60), "60 to 80 ft": (60, 80), "Over 80 ft": (80, 999)}  # in the decision table
LOOKS_LIKE = {  # helps to guess by eye. Assumption: about 10 feet for each floor
    "Up to 30 ft": "like a two-story house",
    "30 to 60 ft": "3 to 6 floors",
    "60 to 80 ft": "6 to 8 floors",
    "Over 80 ft": "more than 8 floors",
}


class Reading(BaseModel):
    """One measurement. The angles are in degrees above the horizon, so the base is usually below zero."""

    steps: int = Field(ge=5, le=200)
    base: float = Field(gt=-80, lt=80)
    top: float = Field(gt=-80, lt=80)


def height(reading: Reading) -> float:
    """In feet. The phone's own height above the ground cancels out, also on a slope."""
    return reading.steps * FEET_PER_STEP * (tan(radians(reading.top)) - tan(radians(reading.base)))


def measure(readings: list[Reading]) -> tuple[int, int] | str:
    """Returns (low, high) in feet, or a sentence that says why it has to be measured again."""
    if any(reading.top <= reading.base for reading in readings):
        return "The top came out lower than the base. Aim at the base first, then at the top."
    if any(reading.top > TOO_STEEP for reading in readings):
        return "You are too close to the tree. Measure again from farther away."
    heights = sorted(height(reading) for reading in readings)
    if any(high > low * (1 + TOO_DIFFERENT) for low, high in pairwise(heights)):
        return "The two results are too far apart. Please measure again."
    return round(heights[0] * (1 - ERROR)), round(heights[-1] * (1 + ERROR))


def height_detail(low: int, high: int, picture: str | None = None):
    """The checklist's detail for a measured height. When it falls in more than one group of the table, the owner decides."""
    groups = [name for name, (start, end) in GROUPS.items() if low < end and high > start]
    clear = len(groups) == 1
    return {
        "answer": groups[0] if clear else "Not sure",
        "state": "ok" if clear else "half",
        "note": f"Measured: about {low} to {high} ft",
        "picture": picture,
        "groups": groups,
        "feet": [low, high],
    }


def guess_detail(group: str):
    """The checklist's detail for a height by eye. It stays "Not sure", so the owner must decide it before the quote."""
    return {"answer": "Not sure", "guess": group, "state": "half", "note": f"The customer's guess: {group}", "picture": None}


def may_measure(found):
    """Measuring starts at the trunk, so only when the film clearly showed no wires and a sound trunk. The customer also checks by eye."""
    wires, trunk = found.get("wires", {}), found.get("trunk", {})
    return wires.get("seen") == "None" and trunk.get("seen") == "None seen" and bool(wires.get("clear") and trunk.get("clear"))
