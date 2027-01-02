import asyncio
import json
import os
import re
import shutil
import sqlite3
from base64 import b64encode
from types import SimpleNamespace as Thing

import pytest
from fastapi.testclient import TestClient
from openai import OpenAIError

import call
import film_check
import limits
import mail
import owner
import server
import storage
import uploads
import visit
from businesses import BUSINESSES
from call import Call
from checklist import FILMED, ITEMS, Checklist, answers_of, make_detail
from fake_openai import FakeModel, fake_client
from height import GROUPS, LOOKS_LIKE, Reading, height, height_detail, may_measure, measure
from price import price_options, price_range
from prompts import UNSAFE, talk
from questions import FACTORS
from sample_jobs import add_sample_jobs

SITE = {"host": "testserver", "origin": "https://testserver"}
KAREN = {"name": "Karen Hill", "email": "Karen@example.com", "phone": "555 0100", "address": "1 Oak St"}
DAVE, MARCUS = BUSINESSES


def log_in(phone, company="dave", customer=KAREN):
    """Asks a company for a quote and enters the code. Returns the code."""
    code = phone.post("/requests", json=customer | {"business": company}).json()["code"]
    assert phone.post("/login", json={"code": code}).status_code == 200
    return code


def log_in_as_owner(phone, company="dave"):
    assert phone.post("/owner/login", json={"code": server.logins.new_code("owner", company)}).status_code == 200


def last_code():
    """The newest code we emailed to someone who signs in."""
    with storage.database() as db:
        return db.execute("SELECT secret FROM logins WHERE kind LIKE '% code' ORDER BY expires DESC").fetchone()["secret"]


def test_points_add_up_to_100():
    assert sum(item["points"] for item in ITEMS.values()) == 100


def test_uncertain_is_half_and_can_be_improved():
    c = Checklist()
    assert c.save("trunk", "None seen", False, "dark") and c.score() == 10
    assert c.save("trunk", "None seen", True, "clear") and c.score() == 20
    assert not c.save("trunk", "None seen", False, "dark again") and not c.save("roof", "Yes", True, "?")


def test_an_item_asked_in_vain_waits_behind_the_others():
    c = Checklist()
    c.tries["job"] = 1
    assert c.next()["id"] == "trunk"
    c.tries = dict.fromkeys(FILMED, 2)
    assert c.next() is None


@pytest.mark.parametrize(
    "line", ["צעד אחד אחורה בבקשה", "כוונו קצת אחורה", "לכו קצת אחורה", "טפסו על הכיסא", "Please step back", "Move back a bit", "Now climb up"]
)
def test_unsafe_lines_are_caught(line):
    assert UNSAFE.search(line)


@pytest.mark.parametrize("line", ["אל תיגעו בכבלים", "לא תיגעו בכלום", "הראו לי את העלים", "Don't touch the cables", "Turn the phone a little"])
def test_safe_lines_pass(line):
    assert not UNSAFE.search(line)


def test_the_same_email_is_the_same_customer(phone):
    log_in(phone)
    assert phone.post("/user", json={"email": "karen@EXAMPLE.com"}).json() == {"known": True}
    phone.post("/requests", json={"email": "karen@EXAMPLE.com", "name": "Someone else"})
    with storage.database() as db:
        assert [tuple(row) for row in db.execute("SELECT name, email FROM customers")] == [("Karen Hill", "karen@example.com")]
        assert db.execute("SELECT count(*) FROM requests").fetchone()[0] == 2


def test_a_new_customer_needs_a_name_and_a_phone(phone):
    assert phone.post("/user", json={"email": "new@example.com"}).json() == {"known": False}
    assert phone.post("/requests", json={"email": "new@example.com"}).status_code == 422


def test_with_a_mail_account_the_code_is_only_in_the_email(phone, monkeypatch):
    monkeypatch.setattr(mail, "is_real", lambda: True)
    monkeypatch.setattr(mail, "send", lambda *_: True)
    assert phone.post("/requests", json=KAREN).json() == {"emailed": True}
    monkeypatch.setattr(mail, "send", lambda *_: False)
    assert phone.post("/requests", json=KAREN).status_code == 502


def test_an_owner_signs_in_with_a_code_that_works_once(phone):
    unknown, known = (phone.post("/owner/code", json={"email": email}).json() for email in ("nobody@example.com", DAVE["email"]))
    assert unknown == known and "code" not in known
    code = last_code()
    assert phone.post("/login", json={"code": code}).status_code == 401  # not a customer's code
    assert phone.post("/owner/login", json={"code": code}).status_code == 200
    assert phone.post("/owner/login", json={"code": code}).status_code == 401


def test_the_owner_gets_a_message_after_each_film(phone):
    number = film_and_send(phone, **OAK)
    with storage.database() as db:
        email = db.execute("SELECT * FROM emails ORDER BY id DESC").fetchone()
    assert email["recipient"] == DAVE["email"] and "$4,300 or" in email["body"] and "People only" in email["body"]
    assert f"owner.html#{number}" in email["body"] and "555 0100" in email["body"]


def start_visit(phone):
    assert phone.post("/visits", json=KAREN).status_code == 401
    log_in_as_owner(phone)
    return phone.post("/visits", json=KAREN).json()["number"]


PICTURES = {"pictures": [{"picture": "data:image/jpeg;base64,AAAA", "second": 3}, {"picture": "data:image/jpeg;base64,BBBB", "second": 9}]}
WORDS = "Take it down. It's a seventy foot oak. Grind the stump and haul it all."
SEEN = [
    film_check.Answer(question="job", answer="Removal", his_words="take it down", sure=True, second=0, note="Removal"),
    film_check.Answer(question="size", answer="60 to 80 ft", his_words="seventy foot oak", sure=True, second=3, note="About 70 feet"),
    film_check.Answer(question="under", answer="House, pool or fence", his_words="", sure=True, second=8, note="A fence"),
    film_check.Answer(question="access", answer="People only", his_words="", sure=False, second=8, note="Narrow gate"),
    film_check.Answer(question="crane", answer="No", his_words="no crane needed", sure=True, second=0, note="Made up"),
    film_check.Answer(question="roof", answer="Yes", his_words="", sure=True, second=0, note="Not in the table"),
]


def test_a_plain_film_fills_the_table_and_the_price_waits(phone, monkeypatch):
    monkeypatch.setattr(visit, "listen", lambda *_: WORDS)
    monkeypatch.setattr(film_check, "ask_agent", lambda *_: SEEN)
    number = start_visit(phone)
    phone.post(f"/jobs/{number}", json={"answers": {"access": "Truck or loader"}})  # the owner's own answer stays
    assert phone.put(f"/visits/{number}/film", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    job = phone.post(f"/visits/{number}/check", json=PICTURES).json()
    assert job["answers"] == {
        "job": "Removal", "size": "60 to 80 ft", "under": "House, pool or fence", "access": "Truck or loader"
    }  # fmt: skip
    assert storage.find_picture(number, "under").endswith("BBBB") and job["found"]["size"]["picture"] is None
    assert job["open"] == ["drag", "trunk", "stump", "haul"] and job["price_hidden"] and job["options"] == []
    rest = {"drag": "Short and flat", "trunk": "None seen", "stump": "Yes", "haul": "Yes"}
    job = phone.post(f"/jobs/{number}", json={"answers": rest}).json()
    assert not job["price_hidden"] and len(job["options"]) == 2


def test_when_the_agent_fails_a_voice_recording_fills_the_table(phone, monkeypatch):
    number = start_visit(phone)

    def broken(*_):
        raise film_check.CheckFailed("The AI is not answering right now.")

    monkeypatch.setattr(visit, "listen", broken)
    monkeypatch.setattr(film_check, "ask_agent", broken)
    assert phone.post(f"/visits/{number}/check", json=PICTURES).status_code == 502
    assert phone.post(f"/visits/{number}/voice", content=b"sound", headers={"content-type": "audio/mp4"}).status_code == 502
    monkeypatch.setattr(visit, "listen", lambda *_: WORDS)
    monkeypatch.setattr(film_check, "ask_agent", lambda *_: SEEN)
    job = phone.post(f"/visits/{number}/voice", content=b"sound", headers={"content-type": "audio/mp4"}).json()
    assert job["answers"] == {"job": "Removal", "size": "60 to 80 ft"}  # only what was really said


def test_a_visit_without_a_key_uses_the_saved_answers(phone, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    number = start_visit(phone)
    job = phone.post(f"/visits/{number}/check", json=PICTURES).json()
    assert job["answers"]["access"] == "People only" and "size" in job["open"] and job["price_hidden"]
    assert phone.post(f"/visits/{number}/voice", content=b"sound").status_code == 502


def test_the_height_from_steps_and_angles():
    assert round(height(Reading(steps=20, base=-6, top=45))) == 55  # 50 feet away: 50 up and 5 down
    assert round(height(Reading(steps=20, base=6, top=45))) == 45  # the tree stands on a slope
    assert measure([Reading(steps=20, base=-6, top=45), Reading(steps=22, base=-5, top=42)]) == (46, 64)


@pytest.mark.parametrize("second, why", [((20, -6, 70), "too close"), ((20, 40, 10), "lower"), ((20, -6, 20), "too far apart")])
def test_a_strange_height_is_measured_again(second, why):
    steps, base, top = second
    assert why in measure([Reading(steps=20, base=-6, top=45), Reading(steps=steps, base=base, top=top)])


def test_a_height_between_two_groups_stays_open():
    assert height_detail(40, 55)["answer"] == "30 to 60 ft"
    between = height_detail(52, 70)
    assert between["answer"] == "Not sure" and between["groups"] == ["30 to 60 ft", "60 to 80 ft"] and between["state"] == "half"


def test_the_customer_measures_only_a_safe_tree(phone):
    readings = {"readings": [{"steps": 20, "base": -6, "top": 45}, {"steps": 25, "base": -5, "top": 38}]}
    job = storage.request_by_code(log_in(phone))
    for near_wires, trunk, allowed in ((True, "None seen", False), (False, "Rot, hollow or dead", False), (False, "None seen", True)):
        storage.update_request(job["id"], found=filmed(job="Removal", trunk=trunk), near_wires=near_wires)
        answer = phone.post("/height", json=readings)
        assert (answer.status_code == 200) == allowed
    assert answer.json()["found"]["groups"] == ["30 to 60 ft", "60 to 80 ft"]
    assert storage.load_request(job["id"])["answers"]["size"] == "Not sure"


def test_a_bad_email_is_refused(phone):
    assert phone.post("/requests", json=KAREN | {"email": "karen"}).status_code == 422


def test_login(phone):
    assert phone.get("/me").status_code == 401
    assert phone.post("/login", json={"code": "WRONG1"}).status_code == 401
    log_in(phone)
    assert phone.get("/me").json()["name"] == "Karen Hill"
    assert phone.get("/jobs").status_code == 401  # a customer is not Dave


def test_too_many_wrong_codes_stop_only_that_visitor(phone):
    code = log_in(phone)
    for _ in range(15):
        phone.post("/login", json={"code": "WRONG1"})
    assert phone.post("/login", json={"code": code}).status_code == 429
    other = TestClient(server.app, base_url="https://testserver", client=("10.0.0.2", 50000))
    assert other.post("/login", json={"code": code}).status_code == 200


def test_nobody_can_flood_an_inbox(phone):
    answers = [phone.post("/owner/code", json={"email": DAVE["email"]}).status_code for _ in range(16)]
    assert answers == [200] * 15 + [429]


def test_one_company_cannot_use_up_the_ai_of_the_others(monkeypatch):
    monkeypatch.setitem(limits.LIMITS, "company's AI", (1, limits.DAY))
    monkeypatch.setitem(limits.LIMITS, "all AI", (2, limits.DAY))
    dave, other, ridge, third = ({"id": number, "business": link} for number, link in enumerate(("dave", "dave", "ridge", "third")))
    assert server.ai_problem(dave) is None and "This company" in server.ai_problem(other)
    assert server.ai_problem(ridge) is None and "The AI" in server.ai_problem(third)


def test_one_film_cannot_use_up_the_ai_of_its_company():
    answers = [server.ai_problem({"id": 1, "business": "dave"}) for _ in range(5)]
    assert answers[:4] == [None] * 4 and "This film" in answers[4]


def test_a_restart_logs_nobody_out(phone):
    log_in_as_owner(phone)
    storage.prepare()
    storage.clean_up()
    assert phone.get("/jobs").status_code == 200
    with storage.database() as db:
        db.execute("UPDATE logins SET expires = 1")
    assert phone.get("/jobs").status_code == 401


def test_the_list_is_light_and_each_picture_has_its_own_address(phone):
    number = film_and_send(phone, **OAK)
    picture = "data:image/jpeg;base64," + b64encode(b"a tree").decode()
    storage.update_request(number, found={"trunk": make_detail("trunk", "None seen", True, "", picture)})
    log_in_as_owner(phone)
    address = phone.get("/jobs").json()["jobs"][0]["found"]["trunk"]["picture"]
    assert address == f"jobs/{number}/pictures/trunk" and phone.get(f"/{address}").content == b"a tree"
    storage.update_request(number, found=storage.load_request(number)["found"])  # saving again keeps it
    assert phone.get(f"/{address}").content == b"a tree" and phone.get(f"/jobs/{number}/pictures/crane").status_code == 404


@pytest.mark.parametrize("change", ["no login", "other site", "busy", "owner"])
def test_who_may_not_call(phone, change):
    if change == "owner":
        log_in_as_owner(phone)
    elif change != "no login":
        log_in(phone)
    server.filming.update({1} if change == "busy" else {})
    headers = SITE | ({"origin": "https://evil.test"} if change == "other site" else {})
    with phone.websocket_connect("wss://testserver/call", headers=headers) as line:
        assert "problem" in line.receive_json()


@pytest.mark.parametrize("why", ["all used", "no answer"])
def test_she_films_alone_when_the_ai_is_not_available(phone, why, monkeypatch):
    monkeypatch.setitem(limits.LIMITS, "all AI", (0 if why == "all used" else 1, limits.DAY))

    async def refuse(**_):
        raise OpenAIError("no answer")

    monkeypatch.setattr(call, "AsyncOpenAI", lambda: Thing(live=Thing(create=refuse)))
    log_in(phone)
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"language": "en", "offer": "offer sdp"})
        assert "tap Finish" in line.receive_json()["alone"]
    assert not server.filming
    assert phone.put("/video", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    assert phone.post("/send").status_code == 200
    log_in_as_owner(phone)
    job = phone.get("/jobs").json()["jobs"][0]
    assert job["has_video"] and "trunk" in job["open"]


def test_a_call_fills_the_checklist(phone, monkeypatch):
    model, settings = FakeModel(), {}
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model, settings))
    code = log_in(phone)
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"language": "he", "offer": "offer sdp"})
        assert line.receive_json() == {"answer": "answer to offer"}
        assert line.receive_json() == {"next": "job"}
        assert "העץ" in line.receive_json()["caption"]
        for moment, second in (("d1", 7.5), ("d2", 9)):  # a later picture must not replace the first one's
            line.send_json({"id": moment, "picture": "data:image/jpeg;base64,AAAA", "second": second})
        model.call_tool("access", "People only", moment="d1")
        assert line.receive_json() == {
            "found": {"id": "access", "state": "ok", "note": "note", "moment": "d1"},
            "score": 20.0,
            "range": None,
            "measure": False,
        }
        model.happen("session.output_transcript.delta", delta=" צעד אחורה")
        line.receive_json()
        model.last_words = "stump"
        line.send_text("done")
        while "ended" not in (message := line.receive_json()):
            assert "problem" not in message
    saved = storage.request_by_code(code)
    assert saved["score"] == 25 and saved["found"]["access"]["second"] == 7.5 and saved["found"]["access"]["picture"]
    kinds = [event["type"] for event in model.sent]
    assert kinds.index("response.item.create") < kinds.index("response.create")
    assert any("נשארים במקום" in event.get("content", "") for event in model.sent)
    assert settings["client"]["data_channel"]["allowed_client_events"] == [] and not server.filming


GROUPS_IN_FEET = {"Up to 30 ft": (20, 28), "30 to 60 ft": (40, 55), "60 to 80 ft": (62, 78), "Over 80 ft": (90, 120), "Not sure": (52, 70)}
OAK = {
    "job": "Removal",
    "size": "60 to 80 ft",
    "under": "House, pool or fence",
    "access": "People only",
    "drag": "Long and sloped",
    "trunk": "Rot, hollow or dead",
    "stump": "Yes",
    "haul": "Yes",
}


def filmed(size=None, **answers):
    """What a film and a height measurement leave behind."""
    c = Checklist()
    for item, answer in answers.items():
        assert c.save(item, answer, True, "seen", None, 3)
    if size:
        c.found["size"] = height_detail(*GROUPS_IN_FEET[size])
    return c.found


def film_and_send(phone, company="dave", customer=KAREN, **answers):
    """A customer's whole way without the live call. Returns the job number."""
    job = storage.request_by_code(log_in(phone, company, customer))
    assert phone.post("/send").status_code == 409  # nothing filmed yet
    found = filmed(**answers)
    storage.update_request(job["id"], found=found, answers=answers_of(found), score=80)
    assert phone.put("/video", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    assert phone.post("/send").status_code == 200
    return job["id"]


def test_only_answers_from_the_table_count():
    c = Checklist()
    assert not c.save("access", "By air", True, "") and c.save("access", "People only", True, "")
    assert not c.save("size", "30 to 60 ft", True, "")  # the AI never says the height
    assert c.save("trunk", "Rot, hollow or dead", False, "maybe a hole") and c.answers()["trunk"] == "Not sure"


def range_of(**answers):
    return price_range(filmed(**answers), DAVE["rates"])


def test_the_range_covers_every_open_question():
    # 16 hours; a crane saves 2 and costs $1,500
    assert range_of(**OAK) == {"low": 4300, "high": 5400, "feet": [62, 78], "guess": None, "no_crane": False}
    unclear = range_of(**{item: answer for item, answer in OAK.items() if item not in ("trunk", "drag")})
    assert unclear["low"] < 4300 and unclear["high"] == 5400


@pytest.mark.parametrize("size", [None, *FACTORS["size"]["answers"]])
@pytest.mark.parametrize("more", [{}, {"access": "People only", "drag": "Long and sloped"}, {"under": "Nothing", "trunk": "None seen"}])
def test_the_owners_first_price_is_inside_the_range(size, more):
    found = filmed(**{"job": "Removal", "size": size, "stump": "Yes", "haul": "Yes"} | more)
    shown = price_range(found, DAVE["rates"])
    if shown:
        options = [option for option in price_options(answers_of(found), DAVE["rates"]) if not (shown["no_crane"] and option["with_crane"])]
        assert options and all(shown["low"] <= option["price"] <= shown["high"] for option in options)


# Amir's own call on 2027-01-02: these answers, and nothing about the trunk or the height when the time was over
CUT_SHORT = {
    "job": "Removal",
    "access": "Truck or loader",
    "drag": "Long or sloped",
    "stump": "No",
    "haul": "Yes",
    "under": "Nothing",
}


@pytest.mark.parametrize(
    "guess, low, high", [("Up to 30 ft", 1100, 1700), ("30 to 60 ft", 1800, 3900), ("60 to 80 ft", 2600, 4600), ("Over 80 ft", 3500, 5600)]
)
def test_a_guessed_height_gives_a_range_and_the_owner_still_decides_it(phone, guess, low, high):
    job = storage.request_by_code(log_in(phone))
    found = filmed(**CUT_SHORT)
    storage.update_request(job["id"], found=found, answers=answers_of(found))
    assert price_range(found, DAVE["rates"]) is None  # what he saw
    answer = phone.post("/height/guess", json={"height": guess}).json()
    shown = answer["range"]
    assert (shown["low"], shown["high"], shown["guess"], shown["no_crane"]) == (low, high, guess, guess == "Up to 30 ft") and answer["score"] == 73
    phone.post("/send")
    log_in_as_owner(phone)
    job = phone.get("/jobs").json()["jobs"][0]
    assert "size" in job["open"] and job["answers"]["size"] == "Not sure"
    assert low <= job["options"][0]["price"] <= high  # his first price is for the same tree
    with storage.database() as db:
        assert f"Height: {guess}, the customer's guess" in db.execute("SELECT body FROM emails WHERE subject LIKE 'New film%'").fetchone()["body"]
    # His own answer replaces the guess
    job = phone.post(f"/jobs/{job['id']}", json={"answers": {"size": "Over 80 ft"}}).json()
    assert "size" not in job["open"] and job["options"][0]["hours"] == 14


def test_a_guess_never_replaces_a_measured_height(phone):
    job = storage.request_by_code(log_in(phone))
    assert phone.post("/height/guess", json={"height": "Very tall"}).status_code == 422
    storage.update_request(job["id"], found=filmed(**CUT_SHORT, size="30 to 60 ft"))
    assert phone.post("/height/guess", json={"height": "Up to 30 ft"}).status_code == 409


def test_measuring_needs_a_trunk_that_the_camera_showed_and_no_wires():
    sure, unsure = ({"trunk": make_detail("trunk", "None seen", clear, "")} for clear in (True, False))
    assert may_measure(sure, False) and not may_measure(sure, True) and not may_measure(unsure, False)


def test_wires_only_stop_the_measuring(phone):
    """They never reach the owner, the price or the score. They stay for the next film of the same tree."""
    job = storage.request_by_code(log_in(phone))
    live = hear(item="trunk", answer="None seen", near_wires=True)
    plain = hear(item="trunk", answer="None seen")
    assert live.near_wires and live.found == plain.found and live.score() == plain.score()
    server.keep(job, live)
    assert phone.post("/height", json={"readings": [{"steps": 20, "base": -6, "top": 45}] * 2}).status_code == 409
    assert phone.get("/me").json()["sent"] is False and "near_wires" not in owner.view(storage.load_request(job["id"]), DAVE)


def test_an_answer_from_an_older_table_does_no_harm(phone):
    """Before version 1 was finished, the table also asked about wires."""
    number = film_and_send(phone, **OAK)
    old = storage.load_request(number)
    wires = {"answer": "Near or touching", "seen": "Near or touching", "clear": True, "state": "ok", "note": "", "picture": None, "second": 3}
    storage.update_request(number, answers=old["answers"] | {"wires": "Near or touching"}, found=old["found"] | {"wires": wires})
    job = storage.load_request(number)
    assert price_range(job["found"], DAVE["rates"]) == range_of(**OAK)
    log_in_as_owner(phone)
    shown = phone.get("/jobs").json()["jobs"][0]
    assert shown["open"] == [] and "wires" not in shown["labels"] and shown["options"][0]["hours"] == 16


def test_every_height_has_something_to_compare_it_with():
    assert [*LOOKS_LIKE] == [*GROUPS] == FACTORS["size"]["answers"][:-1]


@pytest.mark.parametrize("language", ["en", "he"])
def test_each_language_has_its_own_instructions(language):
    assert bool(re.search("[א-ת]", talk(language, "Dave"))) == (language == "he")


def test_no_range_when_we_know_too_little():
    assert range_of(job="Removal") is None and range_of(size="60 to 80 ft") is None  # 2 to 22 hours, and an unknown job
    assert range_of(job="Removal", size="Up to 30 ft") is None  # 2 to 12 hours


def test_the_email_has_the_private_link(phone):
    code = log_in(phone)
    with storage.database() as db:
        assert f"https://testserver/film.html#{code}" in db.execute("SELECT body FROM emails").fetchone()["body"]


def test_the_whole_flow_runs_without_a_key(phone, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("saved_call.SECONDS", 0)
    log_in(phone)
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"offer": "v=0", "language": "he"})
        assert line.receive_json() == {"example": True}
        while (message := line.receive_json()) != {"ended": True}:
            assert "problem" not in message
    assert phone.put("/video", content=b"film", headers={"content-type": "video/webm"}).status_code == 200
    assert phone.post("/send").status_code == 200

    log_in_as_owner(phone)
    job = phone.get("/jobs").json()["jobs"][0]
    answers = {name: OAK[name] for name in job["open"]} | {"crane": "No"}
    job = phone.post(f"/jobs/{job['id']}", json={"answers": answers}).json()
    assert job["open"] == []
    price = job["options"][0]["price"]
    assert phone.post(f"/jobs/{job['id']}/approve", json={"price": price, "with_crane": False}).json()["price"] == price
    assert phone.get(f"/jobs/{job['id']}/quote.pdf").content.startswith(b"%PDF")
    with storage.database() as db:
        assert f"${price:,}" in db.execute("SELECT body FROM emails ORDER BY id DESC").fetchone()["body"]


def test_from_the_film_to_the_quote(phone):
    number = film_and_send(phone, **OAK | {"trunk": "Not sure"})
    log_in_as_owner(phone)
    job = phone.get("/jobs").json()["jobs"][0]
    assert job["open"] == ["trunk"] and [o["with_crane"] for o in job["options"]] == [False, True]
    assert phone.get(f"/jobs/{number}/video").content == b"film"
    approval = {"price": 5000, "with_crane": False}
    assert phone.post(f"/jobs/{number}/approve", json=approval).status_code == 409
    job = phone.post(f"/jobs/{number}", json={"answers": {"trunk": "Rot, hollow or dead", "crane": "No"}}).json()
    assert job["open"] == [] and [o["price"] for o in job["options"]] == [16 * 240 + 260 + 200]
    assert phone.post(f"/jobs/{number}/approve", json=approval).json()["price"] == 5000
    assert phone.get(f"/jobs/{number}/quote.pdf").content.startswith(b"%PDF")
    with storage.database() as db:
        email = db.execute("SELECT * FROM emails ORDER BY id DESC").fetchone()
    assert email["recipient"] == "karen@example.com" and "$5,000" in email["body"] and not email["delivered"]
    assert phone.post(f"/jobs/{number}/approve", json=approval).status_code == 409  # only once


def test_a_trim_asks_less(phone):
    film_and_send(phone, job="Trim", size="Up to 30 ft", haul="No")
    log_in_as_owner(phone)
    assert phone.get("/jobs").json()["jobs"][0]["open"] == []


def test_an_unsent_film_is_not_shown(phone):
    log_in(phone)
    log_in_as_owner(phone)
    assert phone.get("/jobs").json()["jobs"] == []


def test_a_bad_film_does_not_replace_a_good_one(phone, monkeypatch):
    log_in(phone)
    film = {"content-type": "video/mp4"}
    assert phone.put("/video", content=b"film", headers=film).status_code == 200
    monkeypatch.setattr(uploads, "MAX_VIDEO", 10)
    assert phone.put("/video", content=b"a film that is too long", headers=film).status_code == 413
    monkeypatch.setattr(uploads, "KEEP_FREE", 2**60)  # the disk is full
    assert phone.put("/video", content=b"new", headers=film).status_code == 507
    assert [file.read_bytes() for file in storage.videos().iterdir()] == [b"film"]


def test_old_videos_are_deleted():
    old = storage.videos() / "1.mp4"
    old.write_bytes(b"film")
    os.utime(old, (0, 0))
    storage.clean_up()
    assert not old.exists()


def test_the_call_ends_when_its_time_is_over(monkeypatch):
    monkeypatch.setattr(call, "MAX_SECONDS", 0)
    model = FakeModel()
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model))

    async def phone(_):
        pass

    asyncio.run(asyncio.wait_for(call.Call("en", phone, DAVE).run("offer"), 5))
    assert model.sent[-1]["type"] == "session.close"


def test_the_call_moves_on_from_an_item_that_does_not_work(monkeypatch):
    monkeypatch.setattr(call, "ITEM_SECONDS", 0)
    model, shown = FakeModel(), []
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model))

    async def phone(message):
        shown.append(message.get("next"))

    talk = call.Call("en", phone, DAVE)

    async def film():
        running = asyncio.create_task(talk.run("offer"))
        await asyncio.sleep(1.2)
        await talk.close()
        await running

    asyncio.run(film())
    assert [item for item in shown if item][:3] == ["job", "trunk", "under"]


def test_the_two_moments_from_the_calls(phone):
    """The sample jobs. The oak was really a $4,500 job (T1 03:44), and the pine was priced without the crane it needed (T2 01:36)."""
    add_sample_jobs()
    add_sample_jobs()  # a second start doesn't add them again
    log_in_as_owner(phone)
    pine, oak = phone.get("/jobs").json()["jobs"]
    prices = price_range(oak["found"], DAVE["rates"])
    assert oak["open"] == ["trunk"] and prices["low"] < 4500 < prices["high"]
    assert [thing["note"] for thing in oak["other_things"]] == [NEST] and "without a crane" in pine["other_things"][0]["note"]
    assert [option["with_crane"] for option in pine["options"]] == [False, True]
    assert phone.post(f"/jobs/{pine['id']}/approve", json={"price": 2800, "with_crane": False}).status_code == 409


def test_a_film_alone_can_be_sent(phone):
    log_in(phone)
    assert phone.put("/video", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    assert phone.post("/send").status_code == 200


def test_a_broken_answer_from_the_ai_changes_nothing():
    async def broken():
        live = Call("en", to_phone, DAVE)
        live.model = FakeModel()
        for arguments in ("not json", '{"items": [{"item": "size"}]}'):
            await live.handle_saving(
                {"type": "response.output_item.done", "item": {"type": "function_call", "call_id": "c1", "arguments": arguments}}, "d1"
            )
        return live

    async def to_phone(message):
        pass

    live = asyncio.run(broken())
    assert live.list.found == {} and [event["type"] for event in live.model.sent] == ["response.item.create"] * 2


NEST = "There is a wasp nest in the tree"


def hear(*notes, item="haul", answer="Yes", near_wires=False):
    """A call in which the customer also says these things, and the AI saves them with one answer."""

    async def to_phone(_):
        pass

    async def save():
        live = Call("en", to_phone, DAVE)
        live.model = FakeModel()
        live.pictures["d1"] = (None, 45)
        form = {
            "items": [{"item": item, "answer": answer, "sure": True, "note": ""}] if item else [],
            "other_things": notes,
            "near_wires": near_wires,
        }
        tool = {"type": "function_call", "call_id": "c1", "arguments": json.dumps(form)}
        await live.handle_saving({"type": "response.output_item.done", "item": tool}, "d1")
        return live.list

    return asyncio.run(save())


def test_the_owner_sees_other_things_and_they_change_nothing_else(phone):
    log_in(phone)
    plain, heard = hear(), hear(NEST)
    assert heard.found == plain.found and heard.score() == plain.score() and heard.answers() == plain.answers()
    job = storage.request_by_code(log_in(phone))
    storage.update_request(job["id"], found=filmed(**OAK), answers=OAK)
    before = owner.view(storage.load_request(job["id"]), DAVE)
    server.keep(job, hear(NEST, item=None))  # a call with nothing else keeps the answers from before
    after = owner.view(storage.load_request(job["id"]), DAVE)
    assert after.pop("other_things") == [{"note": NEST, "second": 45}] and before.pop("other_things") == []
    assert after == before
    phone.post("/send")
    with storage.database() as db:
        assert NEST in db.execute("SELECT body FROM emails WHERE subject LIKE 'New film%'").fetchone()["body"]


def test_other_things_from_an_earlier_film_stay(phone):
    job = storage.request_by_code(log_in(phone))
    server.keep(job, hear(NEST))
    server.keep(storage.load_request(job["id"]), hear(NEST, "A pipe is buried near the trunk"))
    assert [thing["note"] for thing in storage.load_request(job["id"])["other_things"]] == [NEST, "A pipe is buried near the trunk"]


def test_other_things_are_short_and_few():
    kept = hear(NEST, NEST.upper(), "  ", "long " * 100, *"abcdefgh").other_things
    assert len(kept) == 5 and max(len(thing["note"]) for thing in kept) == 120


def add_table_change(monkeypatch, tmp_path, change):
    """A next version of treez, with one more file of table changes."""
    tables = tmp_path / "tables"
    shutil.copytree(storage.TABLES, tables)
    (tables / "999-next.sql").write_text(change)
    monkeypatch.setattr(storage, "TABLES", tables)


def test_a_new_version_keeps_the_companies_data(monkeypatch, tmp_path):
    """From the first version, which had no numbered files, to this one."""
    monkeypatch.setattr(storage, "DATA", tmp_path / "old")
    storage.videos().mkdir(parents=True)
    with storage.database() as db:
        db.executescript((storage.TABLES / "001-start.sql").read_text())
        db.execute("INSERT INTO customers VALUES (1, 'karen@example.com', 'Karen', '555', '1 Oak St')")
        for number, company in enumerate(("dave", "ridge", "dave"), 1):
            db.execute(
                "INSERT INTO requests (id, customer_id, created_at, business, code) VALUES (?, 1, 0, ?, ?)", (number, company, f"CODE{number}")
            )
    storage.prepare()
    storage.prepare()  # a restart doesn't run it again
    jobs = [storage.load_request(number) for number in (1, 2, 3)]
    assert [(job["name"], job["address"], job["quote_number"]) for job in jobs] == [
        ("Karen", "1 Oak St", 1),
        ("Karen", "1 Oak St", 1),
        ("Karen", "1 Oak St", 2),
    ]
    with sqlite3.connect(tmp_path / "old" / "before-001-start.db") as copy:
        assert copy.execute("SELECT name FROM customers").fetchall() == [("Karen",)]


def test_the_version_before_still_works_on_these_tables():
    """What the first version reads and writes, for a rollback."""
    with storage.database() as db:
        db.execute("INSERT INTO customers VALUES (1, 'karen@example.com', 'Karen', '555', '1 Oak St')")
        db.execute("INSERT INTO requests (customer_id, created_at, business, code, visit) VALUES (1, 0, 'dave', 'CODE1', 0)")
        row = db.execute("SELECT requests.*, name, email, phone, address FROM requests JOIN customers ON customers.id = customer_id").fetchone()
    assert row["name"] == "Karen"
    job = storage.load_request(1)  # and this version reads it later
    assert (job["name"], job["phone"], job["address"], job["quote_number"]) == ("Karen", "555", "1 Oak St", 1)


def test_a_table_change_that_fails_changes_nothing(monkeypatch, tmp_path):
    add_table_change(monkeypatch, tmp_path, "ALTER TABLE businesses ADD COLUMN note TEXT; ALTER TABLE nothing ADD COLUMN x;")
    for _ in range(2):  # a server that fails is started again
        with pytest.raises(sqlite3.OperationalError):
            storage.prepare()
    assert storage.find_business("dave")["name"] == DAVE["name"] and "note" not in storage.find_business("dave")
