"""Draws the quote as a PDF with the owner's own name. What it says is decided in quote.py."""

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fpdf import FPDF

from quote import add_tax

FONTS = Path(__file__).parent / "fonts"
BARK = (43, 21, 9)  # the text and the total bar
CREAM = (255, 233, 194)  # the heading bars
WHITE = (255, 255, 255)
BROWN = (90, 52, 20)  # small text
LINE = (217, 205, 191)  # thin lines between rows
COLUMNS = (106, 18, 28, 28)  # widths in millimeters: item, quantity, unit price, total


# Writes a date the way a customer reads it, such as "January 5, 2027".
def write_date(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


# Shows an amount with cents.
def money(amount: float) -> str:
    return f"${amount:,.2f}"


# Writes one line of text across the page.
def write(pdf: FPDF, text: str, size: int = 10, bold: bool = False, color: Any = BARK, align: Any = "L") -> None:
    pdf.set_font("Open Sans", "B" if bold else "", size)
    pdf.set_text_color(*color)
    pdf.multi_cell(0, size * 0.55, text, align=align, new_x="LMARGIN", new_y="NEXT")


# Writes one row of the table: four texts, each in its own column.
def write_row(pdf: FPDF, texts: tuple[str, str, str, str], size: int = 10, color: Any = BARK) -> None:
    pdf.set_font("Open Sans", "", size)
    pdf.set_text_color(*color)
    for width, text, align in zip(COLUMNS, texts, "LCRR", strict=True):
        pdf.cell(width, 9, text, border="B", align=align)
    pdf.ln()


# Writes a colored bar with a text on the left and maybe an amount on the right.
def write_bar(pdf: FPDF, left: str, right: str, size: int, bar_color: Any, text_color: Any) -> None:
    pdf.set_font("Open Sans", "B", size)
    pdf.set_text_color(*text_color)
    pdf.set_fill_color(*bar_color)
    pdf.cell(100, size * 0.8, f" {left}", fill=True)
    pdf.cell(80, size * 0.8, f"{right} ", fill=True, align="R", new_x="LMARGIN", new_y="NEXT")


# Draws the top of the page: his name and phone, then the number of the quote.
def draw_top(pdf: FPDF, business: dict[str, Any], number: str) -> None:
    write(pdf, business["name"], size=20, bold=True, align="C")
    write(pdf, business["phone"], color=BROWN, align="C")
    pdf.ln(4)
    write(pdf, f"Quote {number}", size=14, bold=True, align="C")
    pdf.ln(4)


# Draws who the quote is for, the date, and how long it is valid.
def draw_details(pdf: FPDF, business: dict[str, Any], customer: dict[str, str], day: date) -> None:
    write(pdf, "Prepared for", size=9, color=BROWN)
    write(pdf, customer["name"], size=12, bold=True)
    for detail in (customer["address"], customer["phone"]):
        if detail:
            write(pdf, detail)
    pdf.ln(3)
    last_day = day + timedelta(days=business["valid_days"])
    write(pdf, f"{write_date(day)}. Valid until {write_date(last_day)}.", color=BROWN)
    pdf.ln(4)


# Draws the whole quote and returns the PDF file.
def draw_quote(
    business: dict[str, Any],
    number: str,
    day: date,
    customer: dict[str, str],
    sections: dict[str, list[dict[str, Any]]],
    price: int,
    note: str,
) -> bytes:
    pdf = FPDF(format="Letter")
    pdf.set_margins(18, 14)
    pdf.set_auto_page_break(True, margin=10)  # long texts still fit on one page
    pdf.set_title(f"Quote {number}")
    pdf.add_font("Open Sans", "", FONTS / "OpenSans-Regular.ttf")
    pdf.add_font("Open Sans", "B", FONTS / "OpenSans-Bold.ttf")
    pdf.set_text_shaping(True)  # writes Hebrew and Arabic names in the right direction
    pdf.set_draw_color(*LINE)
    pdf.add_page()

    draw_top(pdf, business, number)
    draw_details(pdf, business, customer, day)

    for heading, lines in sections.items():
        write_bar(pdf, heading, "", 12, CREAM, BARK)
        write_row(pdf, ("Item", "Quantity", "Unit price", "Total"), size=9, color=BROWN)
        for line in lines:
            if isinstance(line["price"], str):  # "Included" or "Not included"
                write_row(pdf, (line["what"], "", "", line["price"]))
            else:
                write_row(pdf, (line["what"], "1", money(line["price"]), money(line["price"])))
        pdf.ln(5)

    tax, total = add_tax(price, business["tax_percent"])
    if tax:
        write(pdf, f"Subtotal: {money(price)}", align="R")
        write(pdf, f"Sales tax ({business['tax_percent']:g}%): {money(tax)}", align="R")
        pdf.ln(2)
    write_bar(pdf, "Total", money(total), 18, BARK, WHITE)
    pdf.ln(5)
    for text in (note, business["terms"]):
        if text:
            write(pdf, text)
            pdf.ln(2)
    pdf.ln(4)
    write(pdf, f"{business['name']} | {business['phone']}", size=9, color=BROWN, align="C")
    return bytes(pdf.output())
