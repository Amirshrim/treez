"""Reads decision_table.json, the same table as in SecondLook, and knows what each answer means.

"answers" is always a dictionary of factor id to answer, such as {"wires": "None"}.
"""

import json
from pathlib import Path

TABLE = json.loads(Path(__file__).with_name("decision_table.json").read_text())
FACTORS = {factor["id"]: factor for factor in TABLE["factors"]}  # the order in the file is the asking order
CHECKS = [name for name, factor in FACTORS.items() if factor["step"] == "check"]
INCLUDED = [name for name, factor in FACTORS.items() if factor["step"] == "included"]


# Keeps only answers that are on the list and fit this kind of job. A trim has no stump, for example.
def keep_valid(answers: dict[str, str]) -> dict[str, str]:
    is_trim = answers.get("job") == "Trim"
    return {
        name: answer
        for name, answer in answers.items()
        if name in FACTORS and answer in FACTORS[name]["answers"] and not (is_trim and FACTORS[name]["on_a_trim"] == "never")
    }


# Finds the warning that belongs to each risky answer. The one about wires ends when the utility was called.
def warnings(answers: dict[str, str], utility_called: bool) -> dict[str, str]:
    return {
        name: FACTORS[name]["warn"][answer]
        for name, answer in answers.items()
        if answer in FACTORS[name].get("warn", {}) and not (name == "wires" and utility_called)
    }
