"""A tree company signs up by itself, gets its first customer, and pays in test mode after the free month."""

import time

import pytest
from fastapi.testclient import TestClient

import mail
import server
import signup
import storage
from payment import FREE_DAYS, PAID_DAYS, PRICE
from test_backend import KAREN, OAK, film_and_send

NEW = {
    "name": "Green Oak & Sons",
    "owner": "Nora",
    "phone": "(555) 010-0190",
    "email": "Nora@example.com",
    "rates": {"crew_hour": 200, "crane": 1000, "stump": 100, "haul": 50},
    "tax_percent": 7.5,
}
LINK = "green-oak-sons"


def sign_up(phone, **changes):
    """Fills in the form and types the code. Returns what the payment step shows."""
    code = phone.post("/signup", json=NEW | changes).json()["code"]
    return phone.post("/signup/confirm", json={"code": code}).json()


def days_left():
    return round((storage.find_business(LINK)["paid_until"] - time.time()) / storage.DAY)


def let_it_end():
    storage.update_business(LINK, paid_until=time.time() - 1)


def customer():
    return TestClient(server.app, base_url="https://testserver")


def test_from_sign_up_to_the_first_film(phone):
    payment = sign_up(phone)
    assert payment["link"] == LINK and payment["open"] and days_left() == FREE_DAYS
    assert phone.get("/signup").json() == {"free_days": FREE_DAYS, "price": PRICE, "days": PAID_DAYS}
    film_and_send(customer(), LINK, **OAK, wires="Near or touching")
    jobs = phone.get("/jobs").json()["jobs"]
    assert [job["name"] for job in jobs] == ["Karen Hill"] and jobs[0]["options"][0]["price"] == 18 * 200 + 100 + 50


def test_nothing_is_saved_before_the_code(phone):
    phone.post("/signup", json=NEW)
    assert storage.find_business_by_email(NEW["email"]) is None
    assert phone.post("/signup/confirm", json={"code": "AAAAAA"}).status_code == 401
    assert phone.post("/payment").status_code == 401


def test_a_sign_up_code_works_once_and_for_ten_minutes(phone, monkeypatch):
    first, second = (phone.post("/signup", json=NEW | {"email": email}).json()["code"] for email in ("a@example.com", "b@example.com"))
    assert phone.post("/owner/login", json={"code": first}).status_code == 401
    assert [phone.post("/signup/confirm", json={"code": first}).status_code for _ in range(2)] == [200, 401]
    later = time.time() + 11 * 60
    monkeypatch.setattr(time, "time", lambda: later)
    assert phone.post("/signup/confirm", json={"code": second}).status_code == 401


def test_after_the_free_month_no_new_films_come_in(phone):
    sign_up(phone)
    let_it_end()
    assert phone.get(f"/company?link={LINK}").json()["open"] is False
    answer = phone.post("/requests", json=KAREN | {"business": LINK})
    assert answer.status_code == 403 and NEW["phone"] in answer.json()["detail"]
    assert phone.post("/visits", json=KAREN).status_code == 403
    assert phone.get("/jobs").json()["jobs"] == []  # but the owner can sign in


def test_when_the_days_end_the_old_jobs_stay(phone):
    sign_up(phone)
    karen = customer()
    film_and_send(karen, LINK, **OAK)
    code = karen.post("/requests", json=KAREN | {"business": LINK}).json()["code"]
    let_it_end()
    assert karen.post("/requests", json=KAREN | {"business": LINK}).status_code == 403
    assert karen.post("/login", json={"code": code}).status_code == 200  # a film that was already promised
    answer = phone.get("/jobs").json()
    assert len(answer["jobs"]) == 1 and not answer["payment"]["open"]
    assert phone.post("/payment").json()["open"] and days_left() == PAID_DAYS


def test_a_double_tap_pays_once_and_paying_early_keeps_the_days(phone):
    sign_up(phone)
    let_it_end()
    assert [phone.post("/payment").status_code for _ in range(2)] == [200, 409] and days_left() == PAID_DAYS
    storage.update_business(LINK, paid_until=time.time() + 5 * storage.DAY)
    phone.post("/payment")
    assert days_left() == PAID_DAYS + 5


def test_two_payments_at_the_same_moment_count_once(phone):
    sign_up(phone)
    before = storage.find_business(LINK)["paid_until"]
    assert [storage.keep_payment(LINK, before, before + 1) for _ in range(2)] == [True, False]


def test_an_email_that_has_a_company_signs_in_to_it(phone, capsys):
    """The form can't change a company that is already here."""
    before = storage.find_business("dave")
    answer = phone.post("/signup", json=NEW | {"email": before["email"]})
    assert "code" not in answer.json()
    code = capsys.readouterr().out.split()[-1]
    assert phone.post("/signup/confirm", json={"code": code}).json()["link"] == "dave"
    assert storage.find_business("dave") == before


def test_two_sign_ups_with_one_email_make_one_company(phone):
    codes = [phone.post("/signup", json=NEW).json()["code"] for _ in range(2)]
    assert [phone.post("/signup/confirm", json={"code": code}).status_code for code in codes] == [200, 409]


def test_signing_up_again_gives_no_second_free_month(phone, capsys):
    sign_up(phone)
    let_it_end()
    phone.post("/signup", json=NEW | {"name": "Another name", "email": "NORA@example.com"})
    payment = phone.post("/signup/confirm", json={"code": capsys.readouterr().out.split()[-1]}).json()
    assert payment["link"] == LINK and not payment["open"] and payment["can_pay"]


@pytest.mark.parametrize(
    "name, link", [("Dave", "dave-2"), ("Nóra's Trees!", "noras-trees"), ("עצי השרון", "company"), ("../<b>", "b"), ("Ridge  \n Tree", "ridge-tree")]
)
def test_the_link_comes_from_the_name(phone, name, link):
    assert sign_up(phone, name=name)["link"] == link
    assert "\n" not in storage.find_business(link)["name"]


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": "  "},
        {"email": "nora"},
        {"rates": NEW["rates"] | {"crew_hour": 0}},
        {"rates": NEW["rates"] | {"crane": -5}},
        {"rates": {"crew_hour": 200}},
        {"tax_percent": 90},
    ],
)
def test_wrong_details_are_refused(phone, wrong):
    assert phone.post("/signup", json=NEW | wrong).status_code == 422


def test_new_rates_change_only_my_company(phone):
    sign_up(phone)
    dave, paid_until = storage.find_business("dave"), phone.get("/payment").json()["paid_until"]
    new = {"rates": NEW["rates"] | {"crew_hour": 300}, "tax_percent": 0}
    assert phone.post("/rates", json=new | {"link": "dave", "paid_until": 9e9}).status_code == 200  # only the rates are read
    assert phone.get("/rates").json() == new and phone.get("/payment").json()["paid_until"] == paid_until
    assert storage.find_business("dave") == dave


def test_too_many_open_sign_ups_are_stopped(phone, monkeypatch):
    monkeypatch.setattr(signup, "MAX_WAITING", 1)
    assert [phone.post("/signup", json=NEW).status_code for _ in range(2)] == [200, 429]


def test_with_a_mail_account_the_code_is_only_in_the_email(phone, monkeypatch):
    sent = []
    monkeypatch.setattr(mail, "is_real", lambda: True)
    monkeypatch.setattr(mail, "send", lambda *email: sent.append(email) or True)
    known, new = (phone.post("/signup", json=NEW | {"email": email}) for email in ("dave@example.com", "nora@example.com"))
    assert known.content == new.content and len(sent) == 2
