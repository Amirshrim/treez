"""Decides what the customer's quote says. Fixed sentences, so the AI never writes to a customer.

pdf.py draws it. The customer never sees his hours, his rates or his warnings.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from questions import FACTORS, INCLUDED

SOUND_WOOD = "Price assumes sound wood. If we find rot or a hollow we couldn't see from the ground, we stop and talk to you before going on."
DAMAGED_WOOD = "We can see damage in this tree. If we find more once we start, we stop and talk to you before going on."


# Names the main job, such as "Remove the tree, with a crane".
def name_job(answers: dict[str, str], with_crane: bool) -> str:
    action = "Remove" if answers["job"] == "Removal" else "Trim"
    return f"{action} the tree{', with a crane' if with_crane else ''}"


# Splits the agreed price into lines under two headings. A line has a price, or says "Included" or "Not included".
# If he agreed to less than we calculated, the extras get no price of their own, or the tree itself would look too cheap.
def quote_sections(
    answers: dict[str, str],
    price: int,
    with_crane: bool,
    rates: dict[str, int],
    calculated_price: int,
) -> dict[str, list[dict[str, Any]]]:
    extras = {}
    if price >= calculated_price:
        extras = {name: rates[name] for name in INCLUDED if answers.get(name) == "Yes" and rates[name] > 0}

    lines = {}
    for name in INCLUDED:
        if name in answers:
            without_price = "Included" if answers[name] == "Yes" else "Not included"
            lines[name] = {"what": FACTORS[name]["label"], "price": extras.get(name, without_price)}

    job_line = {"what": name_job(answers, with_crane), "price": price - sum(extras.values())}
    sections = {
        "Tree work": [job_line] + ([lines["stump"]] if "stump" in lines else []),
        "Cleanup": [lines["haul"]] if "haul" in lines else [],
    }
    return {heading: section for heading, section in sections.items() if section}


# Calculates the sales tax and the total. Decimal rounds half a cent up, as people do. Plain numbers don't always.
def add_tax(price: int, tax_percent: float) -> tuple[float, float]:
    exact_tax = price * Decimal(str(tax_percent)) / 100
    tax = float(exact_tax.quantize(Decimal("0.01"), ROUND_HALF_UP))
    return tax, price + tax


# Picks the sentence about hidden damage. A trim doesn't need one.
def wood_note(answers: dict[str, str]) -> str:
    if answers["job"] == "Trim":
        return ""
    return DAMAGED_WOOD if answers.get("trunk") == "Rot, hollow or dead" else SOUND_WOOD


# Writes the short message that goes with the PDF.
def write_message(answers: dict[str, str], price: int, with_crane: bool, business: dict[str, Any]) -> str:
    lines = [f"{name_job(answers, with_crane)}: ${price:,}"]
    for name in INCLUDED:
        if name in answers:
            lines.append(f"{FACTORS[name]['label']}: {'included' if answers[name] == 'Yes' else 'not included'}")
    if business["tax_percent"]:
        tax, total = add_tax(price, business["tax_percent"])
        lines.append(f"Sales tax ({business['tax_percent']:g}%): ${tax:,.2f}")
        lines.append(f"Total: ${total:,.2f}")
    if wood_note(answers):
        lines.append(wood_note(answers))
    lines.append(f"{business['name']}, {business['phone']}")
    return "\n".join(lines)


# Writes the email the owner gets when a customer finishes. "job" is what their page shows, see view() in owner.py.
def write_owner_message(job: dict[str, Any], owner: str, link: str) -> str:
    prices = " or ".join(f"${option['price']:,}{' with a crane' if option['with_crane'] else ''}" for option in job["options"])
    lines = [f"Hi {owner}! {job['name']} finished filming. The suggested price is {prices}, based on:", ""]
    based_on = job["answers"]
    if guess := job["found"].get("size", {}).get("guess"):
        based_on = based_on | {"size": f"{guess}, the customer's guess"}
    lines += [f"- {job['labels'][name]}: {based_on.get(name, 'Not answered')}" for name in job["labels"] if name != "crane"]
    if job["other_things"]:
        lines += ["", "The customer also said this. It is not in the price:", *(f"- {thing['note']}" for thing in job["other_things"])]
    if job["open"]:
        lines += ["", "Decide before you approve: " + ", ".join(job["labels"][name].lower() for name in job["open"]) + "."]
    if "wires" in job["warnings"]:
        lines.append(job["warnings"]["wires"])
    lines += ["", f"Watch the film, then approve, edit or call: {link}"]
    if job["phone"]:
        lines.append(f"{job['name']}: {job['phone']}")
    return "\n".join(lines)
