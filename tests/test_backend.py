import asyncio
import os
import re

import pytest
from fastapi.testclient import TestClient

import call
import server
import storage
from call import Call
from checklist import SUBJECTS, Checklist
from fake_openai import FakeModel, fake_client
from price import BUSINESS, price_options, price_range
from prompts import UNSAFE, talk
from questions import FACTORS
from sample_jobs import add_sample_jobs

SITE = {"host": "testserver", "origin": "https://testserver"}
KAREN = {"name": "Karen Hill", "email": "Karen@example.com", "phone": "", "address": "1 Oak St"}


@pytest.fixture
def phone():
    return TestClient(server.app, base_url="https://testserver")


def log_in(phone, subject):
    """Asks for a quote and enters the code. Returns the code."""
    code = phone.post("/requests", json=KAREN | {"subject": subject}).json()["code"]
    assert phone.post("/login", json={"code": code}).status_code == 200
    return code


def log_in_as_owner(phone):
    assert phone.post("/login", json={"code": server.logins.owner_code}).json() == {"owner": True}


def test_points_add_up_to_100():
    assert all(sum(i["points"] for i in s["items"]) == 100 for s in SUBJECTS.values())


def test_uncertain_is_half_and_can_be_improved():
    c = Checklist("plant")
    assert c.save("stem", "Seen", False, "dark") and c.score() == 10
    assert c.save("stem", "Seen", True, "clear") and c.score() == 20
    assert not c.save("stem", "Seen", False, "dark again") and not c.save("roof", "Seen", True, "?")


def test_an_item_asked_in_vain_waits_behind_the_others():
    c = Checklist("plant")
    c.tries["size"] = 1
    assert c.next()["id"] == "wires"
    c.tries = dict.fromkeys(c.items, 2)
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
    log_in(phone, "tree")
    phone.post("/requests", json=KAREN | {"subject": "plant", "email": "karen@EXAMPLE.com", "name": "Karen H."})
    with storage.database() as db:
        assert [tuple(row) for row in db.execute("SELECT name, email FROM customers")] == [("Karen H.", "karen@example.com")]
        assert db.execute("SELECT count(*) FROM requests").fetchone()[0] == 2


def test_a_bad_email_is_refused(phone):
    assert phone.post("/requests", json=KAREN | {"subject": "tree", "email": "karen"}).status_code == 422


def test_login(phone):
    assert phone.get("/me").status_code == 401
    assert phone.post("/login", json={"code": "WRONG1"}).status_code == 401
    log_in(phone, "plant")
    assert phone.get("/me").json()["subject"] == "plant"
    assert phone.get("/jobs").status_code == 401  # a customer is not Dave


def test_too_many_wrong_codes_lock_the_login(phone):
    for _ in range(10):
        phone.post("/login", json={"code": "WRONG1"})
    assert phone.post("/login", json={"code": server.logins.owner_code}).status_code == 429


@pytest.mark.parametrize("change", ["no login", "other site", "all used", "busy", "owner"])
def test_who_may_not_call(phone, change):
    if change == "owner":
        log_in_as_owner(phone)
    elif change != "no login":
        log_in(phone, "plant")
    server.Counters.calls = server.MAX_CALLS if change == "all used" else 0
    server.Counters.busy = change == "busy"
    headers = SITE | ({"origin": "https://evil.test"} if change == "other site" else {})
    with phone.websocket_connect("wss://testserver/call", headers=headers) as line:
        assert "problem" in line.receive_json()


def test_a_call_fills_the_checklist(phone, monkeypatch):
    model, settings = FakeModel(), {}
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model, settings))
    code = log_in(phone, "plant")
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"language": "he", "offer": "offer sdp"})
        assert line.receive_json() == {"answer": "answer to offer"}
        assert line.receive_json() == {"next": "size"}
        assert "הצמח" in line.receive_json()["caption"]
        for moment, second in (("d1", 7.5), ("d2", 9)):  # a later picture must not replace the first one's
            line.send_json({"id": moment, "picture": "data:image/jpeg;base64,AAAA", "second": second})
        model.call_tool("size", moment="d1")
        assert line.receive_json() == {"found": {"id": "size", "state": "ok", "note": "note", "moment": "d1"}, "score": 15.0, "range": None}
        assert line.receive_json() == {"next": "wires"}
        model.happen("session.output_transcript.delta", delta=" צעד אחורה")
        line.receive_json()
        model.last_words = "water"
        line.send_text("done")
        while "ended" not in (message := line.receive_json()):
            assert "problem" not in message
    saved = storage.request_by_code(code)
    assert saved["score"] == 25 and saved["found"]["size"]["second"] == 7.5 and saved["found"]["size"]["picture"]
    kinds = [event["type"] for event in model.sent]
    assert kinds.index("response.item.create") < kinds.index("response.create")
    assert any("נשארים במקום" in event.get("content", "") for event in model.sent)
    assert settings["client"]["data_channel"]["allowed_client_events"] == [] and not server.Counters.busy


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


def film_and_send(phone, **answers):
    """A customer's whole way without the live call. Returns the job number."""
    job = storage.request_by_code(log_in(phone, "tree"))
    assert phone.post("/send").status_code == 409  # nothing filmed yet
    c = Checklist("tree")
    for item, answer in answers.items():
        c.save(item, answer, True, "seen", None, 3)
    storage.update_request(job["id"], found=c.found, answers=c.answers(), score=80)
    assert phone.put("/video", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    assert phone.post("/send").status_code == 200
    return job["id"]


def test_only_answers_from_the_table_count():
    c = Checklist("tree")
    assert not c.save("size", "Very tall", True, "") and c.save("size", "30 to 60 ft", True, "")
    assert c.save("trunk", "Rot, hollow or dead", False, "maybe a hole") and c.answers()["trunk"] == "Not sure"


def range_of(**answers):
    c = Checklist("tree")
    for item, answer in answers.items():
        c.save(item, answer, item != "size", "")
    return price_range(c.found)


def test_the_range_covers_every_open_question():
    clear = OAK | {"wires": "Near or touching"}  # 18 hours; a crane saves 2 and costs $1,500
    assert range_of(**clear) == {"low": 4700, "high": 5800, "size": "60 to 80 ft", "wires": True}
    unclear = range_of(**{item: answer for item, answer in clear.items() if item not in ("wires", "trunk", "drag")})
    assert unclear["low"] < 4700 and unclear["high"] == 5800 and not unclear["wires"]


@pytest.mark.parametrize("size", FACTORS["size"]["answers"][:4])
@pytest.mark.parametrize("more", [{}, {"access": "People only", "drag": "Long and sloped"}, {"under": "Nothing", "wires": "Near or touching"}])
def test_the_owners_first_price_is_inside_the_range(size, more):
    c = Checklist("tree")
    for item, answer in ({"job": "Removal", "size": size, "stump": "Yes", "haul": "Yes"} | more).items():
        c.save(item, answer, item != "size", "")
    shown = price_range(c.found)
    if shown:
        assert all(shown["low"] <= option["price"] <= shown["high"] for option in price_options(c.answers(), BUSINESS["rates"]))


@pytest.mark.parametrize("language", ["en", "he"])
def test_each_language_has_its_own_instructions(language):
    assert bool(re.search("[א-ת]", talk(SUBJECTS["tree"], language))) == (language == "he")


def test_no_range_when_we_know_too_little():
    assert range_of(job="Removal") is None and range_of(size="60 to 80 ft") is None
    assert range_of(job="Removal", size="Up to 30 ft") is None  # 2 to 12 hours


def test_the_email_has_the_private_link(phone):
    code = log_in(phone, "tree")
    with storage.database() as db:
        assert f"https://testserver/#{code}" in db.execute("SELECT body FROM emails").fetchone()["body"]


def test_the_whole_flow_runs_without_a_key(phone, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("saved_call.SECONDS", 0)
    log_in(phone, "tree")
    with phone.websocket_connect("wss://testserver/call", headers=SITE) as line:
        line.send_json({"offer": "v=0", "language": "he"})
        assert line.receive_json() == {"example": True}
        while (message := line.receive_json()) != {"ended": True}:
            assert "problem" not in message
    assert phone.put("/video", content=b"film", headers={"content-type": "video/webm"}).status_code == 200
    assert phone.post("/send").status_code == 200

    log_in_as_owner(phone)
    job = phone.get("/jobs").json()[0]
    answers = {name: OAK[name] for name in job["open"] if name != "wires"} | {"crane": "No"}
    job = phone.post(f"/jobs/{job['id']}", json={"answers": answers, "utility_called": True}).json()
    assert job["open"] == [] and job["range"]["wires"]
    price = job["options"][0]["price"]
    assert phone.post(f"/jobs/{job['id']}/approve", json={"price": price, "with_crane": False}).json()["price"] == price
    assert phone.get(f"/jobs/{job['id']}/quote.pdf").content.startswith(b"%PDF")
    with storage.database() as db:
        assert f"${price:,}" in db.execute("SELECT body FROM emails ORDER BY id DESC").fetchone()["body"]


def test_the_film_never_clears_the_wires():
    c = Checklist("tree")
    c.save("wires", "None", True, "no wires in the picture")
    assert c.answers()["wires"] == "Not sure" and c.found["wires"]["state"] == "half"


def test_wires_that_were_seen_stay_even_when_the_model_is_unsure():
    c = Checklist("tree")
    c.save("wires", "Near or touching", False, "wires above the trees")
    assert c.answers()["wires"] == "Near or touching" and c.found["wires"]["state"] == "half"


def test_from_the_film_to_the_quote(phone):
    number = film_and_send(phone, **OAK, wires="None")
    log_in_as_owner(phone)
    job = phone.get("/jobs").json()[0]
    assert job["open"] == ["wires"] and [o["with_crane"] for o in job["options"]] == [False, True]
    assert phone.get(f"/jobs/{number}/video").content == b"film"
    approval = {"price": 5000, "with_crane": False}
    assert phone.post(f"/jobs/{number}/approve", json=approval).status_code == 409
    job = phone.post(f"/jobs/{number}", json={"answers": {"wires": "None", "crane": "No"}}).json()
    assert job["open"] == [] and [o["price"] for o in job["options"]] == [16 * 240 + 260 + 200]
    assert phone.post(f"/jobs/{number}/approve", json=approval).json()["price"] == 5000
    assert phone.get(f"/jobs/{number}/quote.pdf").content.startswith(b"%PDF")
    with storage.database() as db:
        email = db.execute("SELECT * FROM emails ORDER BY id DESC").fetchone()
    assert email["recipient"] == "karen@example.com" and "$5,000" in email["body"] and not email["delivered"]
    assert phone.post(f"/jobs/{number}/approve", json=approval).status_code == 409  # only once


def test_dave_can_say_he_called_the_utility(phone):
    number = film_and_send(phone, **OAK, wires="Near or touching")
    log_in_as_owner(phone)
    assert phone.post(f"/jobs/{number}", json={"utility_called": True}).json()["open"] == []


def test_a_trim_asks_less(phone):
    film_and_send(phone, job="Trim", size="Up to 30 ft", haul="No")
    log_in_as_owner(phone)
    assert phone.get("/jobs").json()[0]["open"] == ["wires"]


def test_an_unsent_film_is_not_shown(phone):
    log_in(phone, "tree")
    log_in_as_owner(phone)
    assert phone.get("/jobs").json() == []


def test_old_videos_are_deleted():
    old = storage.videos() / "1.mp4"
    old.write_bytes(b"film")
    os.utime(old, (0, 0))
    storage.prepare()
    assert not old.exists()


def test_the_call_ends_when_its_time_is_over(monkeypatch):
    monkeypatch.setattr(call, "MAX_SECONDS", 0)
    model = FakeModel()
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model))

    async def phone(_):
        pass

    asyncio.run(asyncio.wait_for(call.Call("tree", "en", phone).run("offer"), 5))
    assert model.sent[-1]["type"] == "session.close"


def test_the_call_moves_on_from_an_item_that_does_not_work(monkeypatch):
    monkeypatch.setattr(call, "ITEM_SECONDS", 0)
    model, shown = FakeModel(), []
    monkeypatch.setattr(call, "AsyncOpenAI", fake_client(model))

    async def phone(message):
        shown.append(message.get("next"))

    talk = call.Call("plant", "en", phone)

    async def film():
        running = asyncio.create_task(talk.run("offer"))
        await asyncio.sleep(1.2)
        await talk.close()
        await running

    asyncio.run(film())
    assert [item for item in shown if item][:3] == ["size", "wires", "around"]


def test_the_two_moments_from_the_calls(phone):
    """The sample jobs. The oak was really a $4,500 job (T1 03:44), and the power line must stop a price (T1 08:49)."""
    add_sample_jobs()
    add_sample_jobs()  # a second start doesn't add them again
    log_in_as_owner(phone)
    line, oak = phone.get("/jobs").json()
    assert oak["open"] == ["wires", "size", "trunk"] and oak["range"]["low"] < 4500 < oak["range"]["high"]
    assert "wires" in line["open"] and "call the utility" in line["warnings"]["wires"]
    assert phone.post(f"/jobs/{line['id']}/approve", json={"price": 2800, "with_crane": False}).status_code == 409


def test_a_film_alone_can_be_sent(phone):
    log_in(phone, "tree")
    assert phone.put("/video", content=b"film", headers={"content-type": "video/mp4"}).status_code == 200
    assert phone.post("/send").status_code == 200


def test_a_broken_answer_from_the_ai_changes_nothing():
    async def broken():
        live = Call("tree", "en", to_phone)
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
