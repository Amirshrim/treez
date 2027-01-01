"""Sends emails. Without a mail account in .env, an email is only kept in the emails table and the page says so."""

import os
import smtplib
from email.message import EmailMessage

from storage import add_email


def is_real():
    return bool(os.environ.get("MAIL_USER") and os.environ.get("MAIL_PASSWORD"))


def send_code(recipient, subject, text, code):
    """A login code. Without a mail account it is printed, and never shown on the page: it opens people's films and quotes."""
    send(recipient, subject, text)
    if not is_real():
        print(f"Code for {recipient}: {code}", flush=True)


def send(recipient, subject, body, pdf=None):
    """Returns True if the email really went out. MAIL_USER is a Gmail address and MAIL_PASSWORD its app password."""
    delivered = False
    if is_real():
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = os.environ["MAIL_USER"], recipient, subject
        message.set_content(body)
        if pdf:
            message.add_attachment(pdf, maintype="application", subtype="pdf", filename="quote.pdf")
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", timeout=20) as server:
                server.login(os.environ["MAIL_USER"], os.environ["MAIL_PASSWORD"])
                server.send_message(message)
            delivered = True
        except OSError as error:  # every mail and network error is one of these
            print("An email didn't go out:", type(error).__name__, flush=True)
    add_email(recipient, subject, body, delivered)
    return delivered
