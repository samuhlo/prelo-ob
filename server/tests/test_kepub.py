"""Kepub: the Kobo's own reading engine, with every highlight still finding its note."""
import io
import sqlite3
import uuid
import zipfile

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from margen.app import app
from margen.kepub import add_spans
from margen.native import Worker, read_books

TOKEN = "kepub-test-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
X = {"x": "http://www.w3.org/1999/xhtml"}
# Two short notes share one file; the long one has its own.
NOTES = [{"id": "a", "path": "u/a.md", "title": "Primera", "markdown": "# Primera\n\nUna idea. Otra idea.\n\n- Punto uno.\n"},
         {"id": "b", "path": "u/b.md", "title": "Segunda", "markdown": "# Segunda\n\nLa segunda nota habla de discos.\n"},
         {"id": "c", "path": "u/c.md", "title": "Larga", "markdown": "# Larga\n\n" + "Frase de relleno sobre copias. " * 80 + "\n"}]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path / "service"))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    return TestClient(app)


def publish(client, **extra):
    response = client.post("/v1/publications", headers=AUTH, json={"title": "Kepub", "notes": NOTES, "kepub": True, **extra})
    assert response.status_code == 201, response.text
    record = response.json()
    book = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{record['id']}/epub", headers=AUTH).content))
    return record, book


def test_spans_follow_reading_order_and_say_which_note_each_paragraph_belongs_to():
    page = etree.fromstring(
        '<html xmlns="http://www.w3.org/1999/xhtml"><body><div class="article" id="n_a"><h1>Uno</h1><p>Una idea. Otra idea.</p>'
        '<p class="figure"><img src="x.png" alt=""/></p></div><div class="article" id="n_b"><p>Dos <strong>fuerte</strong> fin.</p></div></body></html>')
    owners = add_spans(page)
    spans = page.xpath("//x:span[@class='koboSpan']", namespaces=X)
    # Paragraphs are numbered without gaps; inline markup continues its paragraph.
    assert [s.get("id") for s in spans] == ["kobo.1.1", "kobo.2.1", "kobo.2.2", "kobo.3.1", "kobo.4.1", "kobo.4.2", "kobo.4.3"]
    assert [s.text for s in spans[:3]] == ["Uno", "Una idea. ", "Otra idea."]
    assert spans[3].xpath("x:img", namespaces=X)
    assert page.xpath("//x:body/x:div/@id", namespaces=X) == ["book-columns"]
    assert page.xpath("//x:div[@id='book-columns']/x:div/@id", namespaces=X) == ["book-inner"]
    assert "".join(page.xpath("//x:p[.//x:strong]//text()", namespaces=X)) == "Dos fuerte fin."
    assert owners == [[1, "a"], [4, "b"]]


def test_a_kepub_edition_is_named_for_the_kobo_and_records_where_each_note_starts(client):
    record, book = publish(client)
    assert record["filename"] == f"margen-{record['id']}.kepub.epub" and record["format"] == "kepub"
    shared = next(s["href"] for s in record["sources"] if s["id"] == "a")
    assert shared == next(s["href"] for s in record["sources"] if s["id"] == "b")
    assert [owner for _, owner in record["kobo_spans"][shared]] == ["a", "b"]
    page = etree.fromstring(book.read("EPUB/" + shared))
    assert page.xpath("//x:span[@class='koboSpan']", namespaces=X)
    # Cover and navigation stay as they were.
    assert not etree.fromstring(book.read("EPUB/text/nav.xhtml")).xpath("//x:span[@class='koboSpan']", namespaces=X)
    assert book.namelist()[0] == "mimetype"


@pytest.mark.parametrize("content", ["file:///mnt/onboard/{file}!!EPUB/text/{page}", "/mnt/onboard/{file}!EPUB!text/{page}"])
def test_a_highlight_in_a_kepub_returns_to_its_note_through_its_span(client, content):
    record, _ = publish(client)
    shared = next(s["href"] for s in record["sources"] if s["id"] == "a")
    second = record["kobo_spans"][shared][1][0]
    volume = f"file:///mnt/onboard/{record['filename']}"
    location = content.format(file=record["filename"], page=shared.removeprefix("text/"))
    found = client.post("/v1/highlights/resolve", headers=AUTH, json={"highlights": [
        {"id": "h1", "volume_id": volume, "content_id": location, "start_path": f"span#kobo\\.{second}\\.1", "text": "otra cosa"},
        {"id": "h2", "volume_id": volume, "content_id": location, "start_path": "span#kobo\\.1\\.1", "text": ""}]}).json()["highlights"]
    assert [(h["source"]["id"], h["match"]) for h in found] == [("b", "span"), ("a", "span")]


def heartbeat(client, **extra):
    body = {"state": "ready", "message": "Listo.", "device": "SYNTHETIC-SERIAL", **extra}
    assert client.post("/v1/device", headers=AUTH, json=body).status_code == 200


def test_a_kepub_only_travels_with_a_connector_that_can_carry_it(client):
    record, _ = publish(client, send_to_kobo=True)
    heartbeat(client)
    assert [d["id"] for d in client.get("/v1/deliveries", headers=AUTH).json()] == []
    assert client.get("/v1/library", headers=AUTH).json()["publications"][0]["delivery"] == "queued"
    heartbeat(client, kepub=True)
    assert [d["id"] for d in client.get("/v1/deliveries", headers=AUTH).json()] == [record["id"]]


def test_a_kepub_travels_by_usb_and_its_highlights_come_back(client, tmp_path):
    record, _ = publish(client, send_to_kobo=True)
    heartbeat(client, kepub=True)
    mount, vault = tmp_path / "Kobo", tmp_path / "vault"
    (mount / ".kobo").mkdir(parents=True)
    (mount / ".kobo/version").write_text("SYNTHETIC-SERIAL,hardware,4.38.21908,model")
    (vault / "u").mkdir(parents=True)
    for note in NOTES:
        (vault / note["path"]).write_text(f'---\nmargen_id: {note["id"]}\n---\n{note["markdown"]}')
    shared = next(s["href"] for s in record["sources"] if s["id"] == "a")
    second = record["kobo_spans"][shared][1][0]
    volume = "file:///mnt/onboard/" + record["filename"]
    db = sqlite3.connect(mount / ".kobo/KoboReader.sqlite")
    db.executescript("CREATE TABLE content (ContentID TEXT, ContentType INTEGER, Title TEXT, Attribution TEXT);"
                     "CREATE TABLE Bookmark (BookmarkID TEXT, VolumeID TEXT, ContentID TEXT, StartContainerPath TEXT, Text TEXT,"
                     " Annotation TEXT, DateCreated TEXT, Hidden TEXT);")
    db.execute("INSERT INTO content VALUES (?,6,'Kepub','')", (volume,))
    db.execute("INSERT INTO Bookmark VALUES (?,?,?,?,?,?,?,?)", ("mark", volume, volume + "!!EPUB/" + shared,
               f"span#kobo\\.{second}\\.1", "La segunda nota habla de discos.", "", "2026-12-03T10:00:00Z", "false"))
    db.commit()
    db.close()
    worker = Worker({"vault": str(vault), "state": str(tmp_path / "worker"), "highlights_folder": "Subrayados", "auto_eject": False})

    def api(route, body=None, binary=False):
        response = client.get(route, headers=AUTH) if body is None else client.post(route, headers=AUTH, json=body)
        response.raise_for_status()
        return response.content if binary else response.json()
    worker.api = api
    result = worker.synchronize(mount)
    assert result["sent"] == 1 and result["added"] == 1
    assert (mount / record["filename"]).read_bytes() == (tmp_path / "service" / record["id"] / record["filename"]).read_bytes()
    assert "[[u/b]]" in next((vault / "Subrayados").glob("*.md")).read_text()
    books = read_books(mount)
    assert [b["edition"] for b in books["books"]] == [record["id"]] and books["unimported"] == []


def test_deleting_a_kepub_edition_removes_its_file(client, tmp_path):
    record, _ = publish(client)
    assert client.post(f"/v1/publications/{record['id']}/action", headers=AUTH, json={"action": "delete"}).status_code == 200
    assert not (tmp_path / "service" / record["id"] / record["filename"]).exists()
    assert client.get("/v1/library", headers=AUTH).json()["publications"][0]["available"] is False


def test_an_epub_edition_keeps_its_name_and_no_span_map(client):
    response = client.post("/v1/publications", headers=AUTH, json={"title": "EPUB", "notes": NOTES})
    record = response.json()
    assert record["filename"] == f"margen-{record['id']}.epub" and record.get("format", "epub") == "epub" and not record.get("kobo_spans")
    assert uuid.UUID(record["id"])


def test_a_library_backup_with_a_kepub_edition_restores(client, tmp_path):
    import importlib.util
    from pathlib import Path
    # A backup carries the books of queued and pinned editions.
    record, _ = publish(client, send_to_kobo=True)
    export = tmp_path / "export.zip"
    export.write_bytes(client.get("/v1/backup", headers=AUTH).content)
    spec = importlib.util.spec_from_file_location("margen_restore", Path(__file__).resolve().parents[2] / "scripts/restore_backup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    restored = tmp_path / "restored"
    assert module.restore(export, restored)["editions"] == 1
    assert (restored / record["id"] / record["filename"]).is_file()
