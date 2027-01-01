"""Gives every test its own empty data folder."""

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

os.environ["DATA_FOLDER"] = tempfile.mkdtemp()  # before the backend is imported


@pytest.fixture(autouse=True)
def fresh_data(monkeypatch, tmp_path):
    import server
    import storage
    import visit
    from businesses import add_example_businesses
    from login import Logins

    for name in ("MAIL_USER", "MAIL_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.setattr(storage, "DATA", tmp_path)
    storage.prepare()
    add_example_businesses()
    monkeypatch.setattr(server.logins, "__dict__", Logins().__dict__)
    server.Counters.calls = server.Counters.requests = 0
    server.Counters.busy = False
    visit.Counters.checks = 0


@pytest.fixture
def phone():
    import server

    return TestClient(server.app, base_url="https://testserver")
