import hashlib
import sqlite3
import pytest
from fastapi.testclient import TestClient
from margen import library
from margen.app import app

TOKEN = "heartbeat-test-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path / "service"))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    return tmp_path / "service"


def beat(client, state="disconnected"):
    return client.post("/v1/device", headers=AUTH, json={"state": state, "message": "Conecta el Kobo.", "updater": True}).json()


def digest(root):
    return hashlib.sha256((root / ".library.sqlite").read_bytes()).hexdigest()


def stored(root):
    with sqlite3.connect(root / ".library.sqlite") as db:
        return db.execute("SELECT value FROM settings WHERE key='device'").fetchone()[0]


def test_repeated_heartbeat_does_not_rewrite_the_database(root):
    client = TestClient(app)
    first = beat(client)
    before, row = digest(root), stored(root)
    second = beat(client)
    assert digest(root) == before and stored(root) == row
    # The connector still looks alive: the reply and later reads carry the newest heartbeat.
    assert second["heartbeat_at"] > first["heartbeat_at"]
    assert client.get("/v1/device", headers=AUTH).json()["heartbeat_at"] == second["heartbeat_at"]


def test_a_new_state_is_stored_at_once(root):
    client = TestClient(app)
    beat(client)
    row = stored(root)
    assert beat(client, state="ready")["state"] == "ready"
    assert stored(root) != row and '"ready"' in stored(root)


def test_heartbeat_is_stored_again_once_the_saved_one_is_old(root, monkeypatch):
    client = TestClient(app)
    beat(client)
    row = stored(root)
    monkeypatch.setattr(library, "HEARTBEAT_STORE_SECONDS", 0)
    beat(client)
    assert stored(root) != row
