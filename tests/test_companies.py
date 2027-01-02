"""Many companies in one treez: what one company, or one customer, must never see of another."""

import re
import sqlite3
import threading

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import businesses
import mail
import server
import storage
from businesses import BUSINESSES
from price import price_range
from test_backend import KAREN, OAK, SITE, film_and_send, filmed, last_code, log_in, log_in_as_owner

EMILY = {"name": "Emily Carter", "email": "emily@example.com", "phone": "555 0148", "address": "12 Maple St"}
NO_LOGIN = {"/company", "/user", "/requests", "/login", "/owner/code", "/owner/login", "/my/code", "/my/login"}
SAMPLE = {
    "/jobs/{number}": {"answers": {"stump": "No"}},
    "/jobs/{number}/approve": {"price": 1, "with_crane": False},
    "/visits/{number}/check": {"pictures": []},
    "/visits": KAREN,
    "/owner/height": [],
    "/rates": {"crew_hour": 1, "crane": 1, "stump": 1, "haul": 1},
    "/height/guess": {"height": "Up to 30 ft"},
    "/height": {"readings": [{"steps": 20, "base": -6, "top": 45}] * 2},
}


def browser():
    return TestClient(server.app, base_url="https://testserver")


def owner(company):
    phone = browser()
    log_in_as_owner(phone, company)
    return phone


def customer(email):
    """Someone who signed in to see all their requests."""
    phone = browser()
    phone.post("/my/code", json={"email": email})
    code = last_code()
    assert phone.post("/my/login", json={"code": code}).status_code == 200
    return phone


def routes():
    """Every route of the backend, so a new one is checked without changing this file."""
    for router in (
        server.app.router,
        server.owner.router,
        server.visit.router,
        server.my_requests.router,
    ):
        for route in router.routes:
            if isinstance(route, APIRoute):
                yield from ((method, route.path) for method in route.methods)


ALL = sorted(set(routes()))


def approve(phone, number, price=5000):
    return phone.post(f"/jobs/{number}/approve", json={"price": price, "with_crane": False})


@pytest.mark.parametrize("method, path", [one for one in ALL if one[1] not in NO_LOGIN])
def test_nothing_opens_without_a_login(method, path):
    assert browser().request(method, path.replace("{number}", "1"), json=SAMPLE.get(path)).status_code == 401


@pytest.mark.parametrize("method, path", [one for one in ALL if "{number}" in one[1]])
def test_a_number_of_someone_else_looks_like_one_that_does_not_exist(method, path):
    """Dave's job has everything: a film, pictures, a quote. Marcus and another customer get the same answer as for job 999."""
    path = path.replace("{item}", "trunk")
    number = film_and_send(browser(), "dave", **OAK)
    found = storage.load_request(number)["found"]
    found["trunk"]["picture"] = "data:image/jpeg;base64,AAAA"
    storage.update_request(number, found=found)
    film_and_send(browser(), "ridge", EMILY, **OAK)
    assert approve(owner("dave"), number).status_code == 200
    before = storage.load_request(number)
    mine, stranger = (customer(KAREN["email"]), customer(EMILY["email"])) if path.startswith("/my") else (owner("dave"), owner("ridge"))
    theirs, missing = (stranger.request(method, path.replace("{number}", str(one)), json=SAMPLE.get(path)) for one in (number, 999))
    assert theirs.status_code == missing.status_code == 404 and theirs.content == missing.content
    assert storage.load_request(number) == before
    if method == "GET":
        assert mine.get(path.replace("{number}", str(number))).status_code == 200  # so the 404 is about who asks


def test_each_company_sees_only_its_own_requests():
    for company, one in (("dave", KAREN), ("ridge", KAREN), ("ridge", EMILY)):
        film_and_send(browser(), company, one, **OAK)
    assert [job["name"] for job in owner("dave").get("/jobs").json()["jobs"]] == ["Karen Hill"]
    assert [job["name"] for job in owner("ridge").get("/jobs").json()["jobs"]] == ["Emily Carter", "Karen Hill"]


def test_each_company_has_its_own_rates_and_gets_its_own_emails():
    for company in ("dave", "ridge"):
        film_and_send(browser(), company, **OAK)
    dave, marcus = (owner(company).get("/jobs").json()["jobs"][0]["options"][0]["price"] for company in ("dave", "ridge"))
    assert dave == 16 * 240 + 260 + 200 and marcus == 16 * 280 + 300 + 240
    with storage.database() as db:
        sent = db.execute("SELECT recipient, body FROM emails WHERE subject LIKE 'New film%'").fetchall()
    assert [email["recipient"] for email in sent] == [business["email"] for business in BUSINESSES]
    assert f"${dave:,}" in sent[0]["body"] and f"${marcus:,}" in sent[1]["body"]


def test_a_customer_sees_all_her_requests_and_only_hers():
    first = film_and_send(browser(), "dave", **OAK)
    film_and_send(browser(), "ridge", **OAK)
    film_and_send(browser(), "ridge", EMILY, **OAK)
    log_in(browser(), "ridge")
    approve(owner("dave"), first)
    karen = customer("KAREN@example.com")
    jobs = karen.get("/my/requests").json()
    assert [(job["company"]["name"], job["state"]) for job in jobs] == [
        ("Ridge Tree Care", "open"),
        ("Ridge Tree Care", "sent"),
        ("Dave's Tree Service", "quote"),
    ]
    assert jobs[2]["price"] == 5000 and karen.get(f"/my/requests/{first}/quote.pdf").content.startswith(b"%PDF")
    # A price the company didn't approve, and everything else it works with, stays with the company
    assert jobs[1]["price"] is None and not {"options", "answers", "found", "warnings"} & jobs[1].keys()
    assert browser().post("/login", json={"code": jobs[0]["code"]}).status_code == 200  # she can still film the open one
    assert jobs[1]["code"] is None


def test_the_code_of_one_request_does_not_open_the_others():
    """It can be forwarded to another phone, and without a mail account it is shown on the page."""
    phone = browser()
    code = log_in(phone)
    assert phone.get("/my/requests").status_code == 401 and phone.post("/my/login", json={"code": code}).status_code == 401


def test_each_code_opens_only_its_own_kind_of_login():
    log_in(browser())
    codes = {"/owner/login": server.logins.new_code("owner", "dave"), "/my/login": server.logins.new_code("my", 1)}
    for path, code in codes.items():
        wrong = [other for other in ("/login", "/owner/login", "/my/login") if other != path]
        assert [browser().post(other, json={"code": code}).status_code for other in wrong] == [401, 401]
        assert browser().post(path, json={"code": code}).status_code == 200
        assert browser().post(path, json={"code": code}).status_code == 401  # works once


def test_a_login_cookie_of_one_kind_does_not_work_as_another():
    phone = owner("dave")
    token = phone.cookies["owner"]
    for kind, path in (("my", "/my/requests"), ("customer", "/me")):
        assert browser().get(path, headers={"cookie": f"{kind}={token}"}).status_code == 401


def test_a_visit_does_not_tell_a_company_what_another_one_knows():
    log_in(browser(), "dave")
    marcus = owner("ridge")
    assert marcus.post("/visits", json={"email": KAREN["email"]}).status_code == 422  # must type the details, as for anyone
    marcus.post("/visits", json={"email": KAREN["email"], "name": "K", "phone": "1"})
    job = marcus.get("/jobs").json()["jobs"][0]
    assert (job["name"], job["phone"], job["address"]) == ("K", "1", "")


def test_what_a_company_types_does_not_become_the_customers_user():
    marcus = owner("ridge")
    marcus.post("/visits", json=KAREN | {"name": "Wrong", "phone": "1"})
    assert browser().post("/user", json={"email": KAREN["email"]}).json() == {"known": False}
    number = film_and_send(browser(), "dave", **OAK)
    assert storage.load_request(number)["name"] == "Karen Hill" and storage.find_customer(KAREN["email"])["phone"] == KAREN["phone"]


def test_details_count_only_after_the_emailed_code():
    browser().post("/requests", json=KAREN | {"name": "Someone else"})
    assert storage.find_customer(KAREN["email"]) is None
    log_in(browser())
    assert storage.find_customer(KAREN["email"])["name"] == "Karen Hill"


def test_quote_numbers_start_at_1_in_each_company(monkeypatch):
    printed = []
    draw = server.owner.draw_quote
    monkeypatch.setattr(server.owner, "draw_quote", lambda business, number, *rest: printed.append(number) or draw(business, number, *rest))
    for company in ("dave", "dave", "ridge"):
        number = film_and_send(browser(), company, **OAK)
        assert approve(owner(company), number).status_code == 200
    assert printed == ["1", "2", "1"]


def test_many_requests_at_once_stay_apart():
    """Two companies, twelve phones at the same moment: nothing is lost and no quote number comes twice."""

    def ask(company, one):
        person = {"name": f"{company} {one}", "phone": "1", "address": ""}
        storage.add_request(f"{company}{one}@example.com", person, company)

    phones = [threading.Thread(target=ask, args=(company, one)) for one in range(6) for company in ("dave", "ridge")]
    for phone in phones:
        phone.start()
    for phone in phones:
        phone.join()
    for company in ("dave", "ridge"):
        with storage.database() as db:
            rows = db.execute(
                "SELECT customer_name AS name, quote_number FROM requests WHERE business = ? ORDER BY quote_number", (company,)
            ).fetchall()
        assert [row["quote_number"] for row in rows] == [1, 2, 3, 4, 5, 6] and all(row["name"].startswith(company) for row in rows)


def test_the_customers_range_uses_the_rates_of_the_company_she_asked():
    phone = browser()
    job = storage.request_by_code(log_in(phone, "ridge"))
    found = filmed(**{name: answer for name, answer in OAK.items() if name != "size"} | {"trunk": "None seen"})
    storage.update_request(job["id"], found=found)
    answer = phone.post("/height", json={"readings": [{"steps": 20, "base": -6, "top": 45}] * 2}).json()
    rates = [business["rates"] for business in BUSINESSES]
    found = storage.load_request(job["id"])["found"]
    assert answer["range"] == price_range(found, rates[1]) != price_range(found, rates[0])


def test_the_live_guide_works_for_the_company_she_asked(monkeypatch):
    phone, guides = browser(), []

    def guide(_, to_phone, business):
        guides.append(business["link"])
        raise RuntimeError("enough")

    monkeypatch.setattr(server, "Call", guide)
    log_in(phone, "ridge")
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"offer": "v=0"})
        line.close()
    assert guides == ["ridge"]


def test_nobody_can_film_over_a_companys_visit():
    number = owner("ridge").post("/visits", json=KAREN).json()["number"]
    assert browser().post("/login", json={"code": storage.load_request(number)["code"]}).status_code == 401


def test_two_quick_taps_send_one_quote(monkeypatch):
    number = film_and_send(browser(), **OAK)
    dave, sent = owner("dave"), []
    both = threading.Barrier(2, timeout=10)
    draw = server.owner.draw_quote
    monkeypatch.setattr(server.owner, "draw_quote", lambda *details: (both.wait(), draw(*details))[1])  # both got past the first check
    monkeypatch.setattr(mail, "send", lambda recipient, *_: sent.append(recipient) or True)
    answers = []
    taps = [threading.Thread(target=lambda price: answers.append(approve(dave, number, price).status_code), args=(price,)) for price in (5000, 5001)]
    for tap in taps:
        tap.start()
    for tap in taps:
        tap.join()
    assert sorted(answers) == [200, 409] and sent == ["karen@example.com"]


def test_a_quote_whose_email_failed_can_be_approved_again(monkeypatch):
    number = film_and_send(browser(), **OAK)
    dave = owner("dave")
    monkeypatch.setattr(mail, "is_real", lambda: True)
    monkeypatch.setattr(mail, "send", lambda *_: False)
    assert approve(dave, number).status_code == 502 and storage.load_request(number)["pdf"] is None
    monkeypatch.setattr(mail, "send", lambda *_: True)
    assert approve(dave, number).status_code == 200


def test_films_and_quotes_are_not_kept_by_the_browser():
    number = film_and_send(browser(), **OAK)
    dave = owner("dave")
    approve(dave, number)
    for path in (f"/jobs/{number}/video", f"/jobs/{number}/quote.pdf"):
        assert dave.get(path).headers["cache-control"] == "no-store"


def test_two_companies_cannot_share_a_link_or_an_email():
    new = BUSINESSES[0] | {"link": "new", "email": "new@example.com"}
    for same in ({"link": "dave"}, {"email": "DAVE@example.com"}):
        with pytest.raises(sqlite3.IntegrityError):
            storage.add_business(new | same)
    storage.add_business(new)
    with pytest.raises(sqlite3.IntegrityError):
        storage.update_business("new", email="dave@example.com")
    assert storage.find_business("new")["rates"] == BUSINESSES[0]["rates"]
    assert browser().get("/company?link=new").json()["name"] == new["name"]


def test_an_owner_changes_only_his_own_rates_and_they_stay_after_a_restart(monkeypatch):
    numbers = {company: film_and_send(browser(), company, **OAK) for company in ("dave", "ridge")}
    dave, marcus = owner("dave"), owner("ridge")
    new = {"crew_hour": 300, "crane": 1700, "stump": 270, "haul": 210}
    assert dave.post("/rates", json=new).json() == new
    renamed = [business | {"name": f"{business['name']} 2"} for business in BUSINESSES]
    monkeypatch.setattr(businesses, "BUSINESSES", renamed)
    businesses.save_businesses()  # as at every start: the other details come from the file
    for phone, business, rates in ((dave, renamed[0], new), (marcus, renamed[1], renamed[1]["rates"])):
        page = phone.get("/jobs").json()
        assert (page["rates"], page["name"]) == (rates, business["name"])
        assert page["jobs"][0]["options"][0]["price"] == 16 * rates["crew_hour"] + rates["stump"] + rates["haul"]
    assert approve(dave, numbers["dave"], 5330).status_code == 200


@pytest.mark.parametrize("wrong", [{"crew_hour": 0}, {"crane": -5}, {"stump": "free"}, {"haul": 10**9}, {"crew_hour": None}])
def test_a_rate_that_makes_no_sense_is_not_saved(wrong):
    dave = owner("dave")
    assert dave.post("/rates", json=BUSINESSES[0]["rates"] | wrong).status_code == 422
    assert storage.find_business("dave")["rates"] == BUSINESSES[0]["rates"]


def test_asking_for_a_code_says_the_same_for_every_email():
    log_in(browser())
    for path, known in (("/my/code", KAREN["email"]), ("/owner/code", "dave@example.com")):
        answers = [browser().post(path, json={"email": email}) for email in (known, "nobody@example.com")]
        assert answers[0].content == answers[1].content and not re.search("[A-Z0-9]{6}", answers[0].text)
