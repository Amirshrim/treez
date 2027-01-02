"""Saves and loads everything: one SQLite file and a folder of videos.

The tables are in backend/tables. To change them, add a file with the next number, and end each command in it with a
semicolon. Never edit an old file, because it already ran on the companies' data. A change may only add, so the version
before it still works after a rollback.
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
    """Runs when the backend starts: brings the tables up to date."""
    videos().mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("PRAGMA journal_mode = WAL")  # saving doesn't wait for whoever is reading, and the other way around
    update_tables()


def clean_up():
    """Runs every hour: deletes old videos, logins that ended, and uses that no longer count."""
    now = time.time()
    for video in videos().iterdir():
        if now - video.stat().st_mtime > VIDEO_DAYS * DAY:
            video.unlink()
    with database() as db:
        db.execute("DELETE FROM logins WHERE expires < ?", (now,))
        db.execute("DELETE FROM uses WHERE at < ?", (now - DAY,))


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


# ---------- Companies ----------
RATES = ("crew_hour", "crane", "stump", "haul")


class Taken(Exception):
    """Another company already has this link or this email."""


def _business(row):
    """A company as the code uses it: its four rates are together, under "rates"."""
    if row is None:
        return None
    business = dict(row)
    return business | {"rates": {rate: business.pop(rate) for rate in RATES}}


def _columns(business):
    """The other way around."""
    columns = business | business.get("rates", {})
    columns.pop("rates", None)
    return columns | ({"email": columns["email"].strip().lower()} if "email" in columns else {})


def find_business(link):
    with database() as db:
        return _business(db.execute("SELECT * FROM businesses WHERE link = ?", (link,)).fetchone())


def find_business_by_email(email):
    with database() as db:
        return _business(db.execute("SELECT * FROM businesses WHERE email = ?", (email.strip().lower(),)).fetchone())


def add_business(business):
    columns = _columns(business)
    try:
        with database() as db:
            db.execute(f"INSERT INTO businesses ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", tuple(columns.values()))
    except sqlite3.IntegrityError as error:
        raise Taken from error


def update_business(link, **changes):
    """Saves the given columns of one company."""
    columns = _columns(changes)
    try:
        with database() as db:
            db.execute(f"UPDATE businesses SET {', '.join(f'{column} = ?' for column in columns)} WHERE link = ?", (*columns.values(), link))
    except sqlite3.IntegrityError as error:
        raise Taken from error


def keep_payment(link, before, paid_until):
    """Saves a payment. Returns False if another one came in since "before" was read, so two quick taps can't pay twice."""
    with database() as db:
        changed = db.execute("UPDATE businesses SET paid_until = ? WHERE link = ? AND paid_until = ?", (paid_until, link, before))
        return changed.rowcount == 1


# ---------- Logins and limits ----------
def add_login(secret, kind, who, seconds):
    with database() as db:
        db.execute("INSERT INTO logins (secret, kind, who, expires) VALUES (?, ?, ?, ?)", (secret, kind, json.dumps(who), time.time() + seconds))


def find_login(secret, kind):
    with database() as db:
        row = db.execute("SELECT who FROM logins WHERE secret = ? AND kind = ? AND expires > ?", (secret, kind, time.time())).fetchone()
        return json.loads(row["who"]) if row else None


def use_code(code, kind):
    """Like find_login, and deletes the code in the same step, so it can't work twice."""
    with database() as db:
        row = db.execute("DELETE FROM logins WHERE secret = ? AND kind = ? AND expires > ? RETURNING who", (code, kind, time.time())).fetchone()
        return json.loads(row["who"]) if row else None


def add_use(what, who, most, seconds):
    """Counts one use. Returns False, and counts nothing, if there were already this many in the last seconds."""
    with database() as db:
        now = time.time()
        return db.execute(
            "INSERT INTO uses (what, who, at) SELECT ?, ?, ? WHERE (SELECT count(*) FROM uses WHERE what = ? AND who = ? AND at > ?) < ?",
            (what, who, now, what, who, now - seconds, most),
        ).rowcount == 1  # fmt: skip


# ---------- Customers and their requests ----------
def find_customer(email):
    """A customer who already typed an emailed code, so the details are really theirs."""
    with database() as db:
        return db.execute("SELECT * FROM customers WHERE email = ? AND name != ''", (email.strip().lower(),)).fetchone()


def add_request(email, details, business, visit=False):
    """Opens a quote request at one company. "details" are the customer's name, phone and address. Returns the request."""
    with database() as db:
        db.execute("INSERT INTO customers (email, name, phone, address) VALUES (?, '', '', '') ON CONFLICT (email) DO NOTHING", (email.lower(),))
        number = db.execute(
            """INSERT INTO requests (customer_id, customer_name, customer_phone, customer_address, created_at, business, code, visit, quote_number)
            SELECT id, ?, ?, ?, ?, ?, ?, ?, (SELECT coalesce(max(quote_number), 0) + 1 FROM requests WHERE business = ?)
            FROM customers WHERE email = ? RETURNING id""",
            (details["name"], details["phone"], details["address"], time.time(), business, new_code(), visit, business, email.lower()),
        ).fetchone()["id"]
    return load_request(number)


def keep_details(job):
    """The customer typed the emailed code, so the email is theirs. The first time, their details are kept for the next request."""
    with database() as db:
        details = (job["name"], job["phone"], job["address"], job["customer_id"])
        db.execute("UPDATE customers SET name = ?, phone = ?, address = ? WHERE id = ? AND name = ''", details)


def _read(row):
    return (
        dict(row) | {"found": json.loads(row["found"]), "answers": json.loads(row["answers"]), "other_things": json.loads(row["other_things"])}
        if row
        else None
    )


WITH_EMAIL = """SELECT requests.*, customer_name AS name, customer_phone AS phone, customer_address AS address, email
    FROM requests JOIN customers ON customers.id = customer_id"""


def request_by_code(code):
    """A visit has no code to type: the company filmed it."""
    with database() as db:
        fresh = time.time() - CODE_DAYS * DAY
        return _read(db.execute(f"{WITH_EMAIL} WHERE code = ? AND created_at > ? AND visit = 0", (code, fresh)).fetchone())


def load_request(number):
    """For the customer who is filming it, and for our own use. A company goes through sent_request."""
    with database() as db:
        return _read(db.execute(f"{WITH_EMAIL} WHERE requests.id = ?", (number,)).fetchone())


SENT_TO = f"{WITH_EMAIL} WHERE business = ? AND sent_at IS NOT NULL"  # all that a company may see


def sent_request(number, business):
    with database() as db:
        return _read(db.execute(f"{SENT_TO} AND requests.id = ?", (business, number)).fetchone())


def sent_requests(business):
    """What the owner of one company sees, newest first."""
    with database() as db:
        return [_read(row) for row in db.execute(f"{SENT_TO} ORDER BY sent_at DESC", (business,))]


def requests_of(customer):
    """What one customer sees: everything sent, to any company, and films that can still be made. Newest first."""
    with database() as db:
        fresh = time.time() - CODE_DAYS * DAY
        rows = db.execute(
            f"{WITH_EMAIL} WHERE customer_id = ? AND (sent_at IS NOT NULL OR created_at > ?) ORDER BY created_at DESC", (customer, fresh)
        )
        return [_read(row) for row in rows]


def keep_quote(number, price, pdf):
    """Saves the approved quote. Returns False if there already is one, so two quick taps can't send two emails."""
    with database() as db:
        return db.execute("UPDATE requests SET price = ?, pdf = ? WHERE id = ? AND price IS NULL", (price, pdf, number)).rowcount == 1


def _put_aside(db, number, found):
    """Moves new pictures to their own table and leaves the address of each one, so a company's list stays light."""
    light = {}
    for item, detail in found.items():
        if (detail["picture"] or "").startswith("data:"):
            db.execute("INSERT OR REPLACE INTO pictures (request_id, item, picture) VALUES (?, ?, ?)", (number, item, detail["picture"]))
            detail = detail | {"picture": f"jobs/{number}/pictures/{item}"}
        light[item] = detail
    return light


def find_picture(number, item):
    with database() as db:
        row = db.execute("SELECT picture FROM pictures WHERE request_id = ? AND item = ?", (number, item)).fetchone()
        return row["picture"] if row else None


def update_request(number, **changes):
    """Saves the given columns of one request."""
    with database() as db:
        if "found" in changes:
            changes["found"] = _put_aside(db, number, changes["found"])
        values = [json.dumps(value) if isinstance(value, dict | list) else value for value in changes.values()]
        db.execute(f"UPDATE requests SET {', '.join(f'{column} = ?' for column in changes)} WHERE id = ?", (*values, number))


def add_email(recipient, subject, body, delivered):
    with database() as db:
        db.execute(
            "INSERT INTO emails (sent_at, recipient, subject, body, delivered) VALUES (?, ?, ?, ?, ?)",
            (time.time(), recipient, subject, body, delivered),
        )
