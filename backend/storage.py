"""Saves and loads everything: one SQLite file and a folder of videos.

The tables are in backend/tables. To change them, add a file with the next number, and end each command in it with a
semicolon. Never edit an old file, because it already ran on the companies' data. A change may only add, so the version before it still works after a rollback.
"""

import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DATA = Path(os.environ.get("DATA_FOLDER", Path(__file__).parent.parent / "data"))
VIDEO_DAYS = 30  # then a customer's video is deleted
CODE_DAYS = 7  # then an invitation code stops working
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # without letters that look alike
DAY = 24 * 60 * 60
TABLES = Path(__file__).with_name("tables")


def new_code():
    return "".join(secrets.choice(LETTERS) for _ in range(6))


@contextmanager
def database():
    """Opens the file, saves the changes at the end and closes it. An error cancels the changes."""
    connection = sqlite3.connect(DATA / "treez.db")
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def prepare():
    """Runs when the backend starts: brings the tables up to date and deletes old videos."""
    videos().mkdir(parents=True, exist_ok=True)
    update_tables()
    for video in videos().iterdir():
        if time.time() - video.stat().st_mtime > VIDEO_DAYS * DAY:
            video.unlink()


def update_tables():
    """Runs the files in backend/tables that this database hasn't had yet. Each one is saved completely or not at all."""
    with database() as db:
        last = db.execute("PRAGMA user_version").fetchone()[0]  # the number of the last file that ran
        waiting = [file for file in sorted(TABLES.glob("*.sql")) if int(file.name[:3]) > last]
        if waiting and db.execute("SELECT 1 FROM sqlite_master").fetchone():  # not a new database, so keep a copy from before the change
            copy = DATA / f"before-{waiting[0].stem}.db"
            copy.unlink(missing_ok=True)  # left by a change that failed
            db.execute("VACUUM INTO ?", (str(copy),))
        for file in waiting:
            db.executescript(f"BEGIN;\n{file.read_text()}\n;PRAGMA user_version = {int(file.name[:3])};\nCOMMIT;")


def videos():
    return DATA / "videos"


def find_customer(email):
    with database() as db:
        return db.execute("SELECT * FROM customers WHERE email = ?", (email.lower(),)).fetchone()


def add_customer(email, name, phone, address):
    """Adds a new customer. One we already know stays as it is, because this comes before the emailed code."""
    with database() as db:
        db.execute(
            "INSERT INTO customers (email, name, phone, address) VALUES (?, ?, ?, ?) ON CONFLICT (email) DO NOTHING",
            (email.lower(), name, phone, address),
        )


def add_request(email, business, visit=False):
    """Opens a quote request of a known customer. Returns its code."""
    code = new_code()
    customer = find_customer(email)["id"]
    with database() as db:
        db.execute(
            "INSERT INTO requests (customer_id, created_at, business, code, visit) VALUES (?, ?, ?, ?, ?)",
            (customer, time.time(), business, code, visit),
        )
    return code


def _read(row):
    return dict(row) | {"found": json.loads(row["found"]), "answers": json.loads(row["answers"])} if row else None


WITH_CUSTOMER = "SELECT requests.*, name, email, phone, address FROM requests JOIN customers ON customers.id = customer_id"


def request_by_code(code):
    with database() as db:
        return _read(db.execute(f"{WITH_CUSTOMER} WHERE code = ? AND created_at > ?", (code, time.time() - CODE_DAYS * DAY)).fetchone())


def load_request(number):
    with database() as db:
        return _read(db.execute(f"{WITH_CUSTOMER} WHERE requests.id = ?", (number,)).fetchone())


def sent_requests(business):
    """What the owner of one company sees, newest first."""
    with database() as db:
        return [_read(row) for row in db.execute(f"{WITH_CUSTOMER} WHERE business = ? AND sent_at IS NOT NULL ORDER BY sent_at DESC", (business,))]


def update_request(number, **changes):
    """Saves the given columns of one request."""
    values = [json.dumps(value) if isinstance(value, dict) else value for value in changes.values()]
    with database() as db:
        db.execute(f"UPDATE requests SET {', '.join(f'{column} = ?' for column in changes)} WHERE id = ?", (*values, number))


def add_email(recipient, subject, body, delivered):
    with database() as db:
        db.execute(
            "INSERT INTO emails (sent_at, recipient, subject, body, delivered) VALUES (?, ?, ?, ?, ?)",
            (time.time(), recipient, subject, body, delivered),
        )
