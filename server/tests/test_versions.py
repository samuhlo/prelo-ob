"""Nueva versión de un cuaderno: one connection imports the old book's highlights, removes it and copies the new one."""
import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

from margen.app import app
from margen.native import Worker

TOKEN = "versions-test-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
NOTE = {"id": str(uuid.uuid4()), "path": "u/docker.md", "title": "Docker", "markdown": "# Docker\n\nUna imagen es una plantilla.\n"}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path / "service"))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    client = TestClient(app)
    mount, vault = tmp_path / "Kobo", tmp_path / "vault"
    (mount / ".kobo").mkdir(parents=True)
    (mount / ".kobo/version").write_text("SYNTHETIC-SERIAL,hardware,4.38.21908,model")
    db = sqlite3.connect(mount / ".kobo/KoboReader.sqlite")
    db.executescript("CREATE TABLE content (ContentID TEXT, ContentType INTEGER, Title TEXT, Attribution TEXT);"
                     "CREATE TABLE Bookmark (BookmarkID TEXT, VolumeID TEXT, ContentID TEXT, StartContainerPath TEXT, Text TEXT,"
                     " Annotation TEXT, DateCreated TEXT, Hidden TEXT);")
    db.commit()
    db.close()
    (vault / "u").mkdir(parents=True)
    (vault / NOTE["path"]).write_text(f'---\nmargen_id: {NOTE["id"]}\n---\n{NOTE["markdown"]}')
    worker = Worker({"vault": str(vault), "state": str(tmp_path / "worker"), "highlights_folder": "Subrayados", "auto_eject": False})

    def api(route, body=None, binary=False):
        response = client.get(route, headers=AUTH) if body is None else client.post(route, headers=AUTH, json=body)
        response.raise_for_status()
        return response.content if binary else response.json()
    worker.api = api
    return client, mount, vault, worker


def publish(client, **extra):
    response = client.post("/v1/publications", headers=AUTH, json={
        "title": "Cuaderno", "style": "notebook", "folder": "u", "notes": [NOTE], "send_to_kobo": True, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def read_on_kobo(mount, record):
    """The reader imports the copied book and the student highlights a sentence."""
    volume = "file:///mnt/onboard/" + record["filename"]
    db = sqlite3.connect(mount / ".kobo/KoboReader.sqlite")
    db.execute("INSERT INTO content VALUES (?,6,'Cuaderno','')", (volume,))
    db.execute("INSERT INTO Bookmark VALUES (?,?,?,?,?,?,?,?)", ("mark", volume, volume + "#(1)",
               f"EPUB/{record['sources'][0]['href']}#point(/1/4/2/3:1)", "Una imagen es una plantilla.", "", "2026-12-03T10:00:00Z", "false"))
    db.commit()
    db.close()


def test_a_new_version_imports_the_old_highlights_then_replaces_the_book_in_one_connection(setup):
    client, mount, vault, worker = setup
    old = publish(client)
    worker.synchronize(mount)
    read_on_kobo(mount, old)
    new = publish(client, replaces=old["id"])
    assert new["replaces"] == old["id"] and "retirará" in new["replacement"]
    removal = [c for c in client.get("/v1/kobo", headers=AUTH).json()["commands"] if c["kind"] == "remove"]
    assert [(c["path"], c["state"]) for c in removal] == [(old["filename"], "pending")]
    result = worker.synchronize(mount)
    assert result["added"] == 1 and result["changes"] == 1 and result["sent"] == 1
    assert not (mount / old["filename"]).exists() and (mount / new["filename"]).is_file()
    assert "[[u/docker]]" in next((vault / "Subrayados").glob("*.md")).read_text()
    library = {p["id"]: p for p in client.get("/v1/library", headers=AUTH).json()["publications"]}
    assert library[new["id"]]["replaces"] == old["id"] and library[new["id"]]["folder"] == "u"
    # The old edition stays in the library: its highlights keep resolving.
    assert library[old["id"]]["available"] is True


def test_nothing_is_removed_when_the_old_version_never_reached_the_kobo(setup):
    client, *_ = setup
    old = publish(client, send_to_kobo=False)
    new = publish(client, replaces=old["id"])
    assert "no se envió" in new["replacement"]
    assert not client.get("/v1/kobo", headers=AUTH).json()["commands"]


def test_the_old_book_stays_while_the_new_one_cannot_travel(setup):
    client, mount, _, worker = setup
    old = publish(client)
    worker.synchronize(mount)
    kept = publish(client, replaces=old["id"], send_to_kobo=False)
    assert "no está en cola" in kept["replacement"]
    # A kepub waits for a connector that can carry it; the reader must not lose its book meanwhile.
    client.post("/v1/device", headers=AUTH, json={"state": "ready", "message": "", "device": worker.api("/v1/kobo")["device"]})
    held = publish(client, replaces=old["id"], kepub=True)
    assert "conector" in held["replacement"]
    assert not [c for c in client.get("/v1/kobo", headers=AUTH).json()["commands"] if c["kind"] == "remove"]


def test_a_new_version_names_an_edition_or_nothing(setup):
    client, *_ = setup
    assert client.post("/v1/publications", headers=AUTH, json={
        "title": "X", "style": "notebook", "notes": [NOTE], "replaces": "../otra"}).status_code == 422
    missing = publish(client, replaces=str(uuid.uuid4()))
    assert "ya no está" in missing["replacement"]
    assert client.post("/v1/publications", headers=AUTH, json={
        "title": "X", "notes": [NOTE], "replaces": str(uuid.uuid4())}).status_code == 422


@pytest.mark.parametrize("action", ["cancel", "delete"])
def test_taking_the_new_version_off_the_queue_keeps_the_old_book_on_the_kobo(setup, action):
    client, mount, _, worker = setup
    old = publish(client)
    worker.synchronize(mount)
    new = publish(client, replaces=old["id"])
    assert client.post(f"/v1/publications/{new['id']}/action", headers=AUTH, json={"action": action}).status_code == 200
    removal = [c for c in client.get("/v1/kobo", headers=AUTH).json()["commands"] if c["kind"] == "remove"]
    assert [c["state"] for c in removal] == ["cancelled"]
    worker.synchronize(mount)
    assert (mount / old["filename"]).is_file()
