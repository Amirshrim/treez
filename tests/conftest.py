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
    from businesses import add_example_businesses

    for name in ("MAIL_USER", "MAIL_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")
    monkeypatch.setattr(storage, "DATA", tmp_path)
    storage.prepare()
    add_example_businesses()
    server.filming.clear()


@pytest.fixture
def phone():
    import server

    return TestClient(server.app, base_url="https://testserver")
