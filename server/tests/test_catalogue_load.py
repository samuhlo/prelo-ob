"""Polling the library must stay cheap: no repeated migrations, writes or manifest parsing."""
import json
import sqlite3
import uuid
import pytest
from fastapi.testclient import TestClient
from margen import library
from margen.app import app

TOKEN = "catalogue-test-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}


def edition(root, title="Cuaderno", sources=None):
    identity = str(uuid.uuid4())
    folder = root / identity
    folder.mkdir(parents=True)
    (folder / f"margen-{identity}.epub").write_bytes(b"epub")
    sources = sources or [{"id": "a", "path": "a.md", "title": "A", "sha256": "0" * 64,
                           "href": "text/n_a.xhtml", "text": "texto de a"}]
    (folder / "manifest.json").write_text(json.dumps({
        "id": identity, "filename": f"margen-{identity}.epub", "created_at": "2026-12-01T10:00:00+00:00",
        "title": title, "subtitle": "", "sources": sources}))
    return identity


def statements(monkeypatch):
    """SQL run on every connection opened from now on."""
    seen, connect = [], sqlite3.connect

    def traced(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_trace_callback(seen.append)
        return db
    monkeypatch.setattr(library.sqlite3, "connect", traced)
    return seen


def test_the_schema_is_prepared_once_per_database(tmp_path, monkeypatch):
    library.inventory(tmp_path)
    seen = statements(monkeypatch)
    library.inventory(tmp_path)
    assert seen and not [s for s in seen if s.lstrip().upper().startswith(("CREATE", "UPDATE", "INSERT"))]


def test_a_replaced_database_is_prepared_again(tmp_path):
    library.save_inventory(tmp_path, {"device": "A", "books": []})
    (tmp_path / ".library.sqlite").unlink()
    assert library.inventory(tmp_path) is None
    library.save_inventory(tmp_path, {"device": "B", "books": []})
    assert library.inventory(tmp_path)["device"] == "B"


def test_reading_the_catalogue_again_does_not_write(tmp_path, monkeypatch):
    edition(tmp_path)
    library.records(tmp_path)
    seen = statements(monkeypatch)
    library.records(tmp_path)
    library.dashboard(tmp_path)
    assert not [s for s in seen if s.lstrip().upper().startswith(("CREATE", "UPDATE", "INSERT", "DELETE"))]


def test_each_manifest_is_parsed_once_until_it_changes(tmp_path, monkeypatch):
    identity = edition(tmp_path)
    loads, load = [], library.load_manifest
    monkeypatch.setattr(library, "load_manifest", lambda path: loads.append(path) or load(path))
    for _ in range(3):
        assert library.records(tmp_path)[0]["title"] == "Cuaderno"
    assert len(loads) == 1
    manifest = tmp_path / identity / "manifest.json"
    manifest.write_text(manifest.read_text().replace('"Cuaderno"', '"Cuaderno revisado"'))
    assert library.records(tmp_path)[0]["title"] == "Cuaderno revisado"
    assert len(loads) == 2


def test_a_lost_catalogue_row_is_adopted_again(tmp_path):
    identity = edition(tmp_path)
    library.records(tmp_path)
    with sqlite3.connect(tmp_path / ".library.sqlite") as db:
        db.execute("DELETE FROM editions")
    assert library.records(tmp_path)[0]["id"] == identity


def test_the_catalogue_leaves_note_text_out_but_highlights_still_match_it(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    shared = "text/n_a.xhtml"
    identity = edition(tmp_path, sources=[
        {"id": "a", "path": "a.md", "title": "A", "sha256": "0" * 64, "href": shared, "text": "primera idea"},
        {"id": "b", "path": "b.md", "title": "B", "sha256": "1" * 64, "href": shared, "text": "segunda idea breve"}])
    assert all("text" not in s for s in library.records(tmp_path)[0]["sources"])
    client = TestClient(app)
    found = client.post("/v1/highlights/resolve", headers=AUTH, json={"highlights": [
        {"id": "h", "volume_id": f"margen-{identity}.epub", "content_id": shared, "text": "Segunda idea"}]}).json()
    assert found["highlights"][0]["match"] == "exact_text"
    assert found["highlights"][0]["source"]["id"] == "b"


@pytest.mark.parametrize("damage", ['{"id": 1}', "{"])
def test_a_damaged_manifest_is_reported_on_every_read(tmp_path, damage):
    identity = edition(tmp_path)
    (tmp_path / identity / "manifest.json").write_text(damage)
    for _ in range(2):
        issues = []
        assert library.records(tmp_path, issues) == []
        assert issues == [{"edition": identity, "kind": "invalid_manifest"}]


def test_storage_counts_library_binaries_and_nothing_else(tmp_path):
    identity = edition(tmp_path)
    (tmp_path / identity / "cover.svg").write_bytes(b"12345")
    (tmp_path / ".building-x").mkdir()
    (tmp_path / ".building-x" / "margen-x.epub").write_bytes(b"123")
    (tmp_path / ".uploads").mkdir()
    (tmp_path / ".uploads" / "book.epub").write_bytes(b"1234567")
    (tmp_path / ".art-cache").mkdir()
    (tmp_path / ".art-cache" / "art").write_bytes(b"12")
    (tmp_path / ".jobs").mkdir()
    (tmp_path / ".jobs" / "job.json").write_bytes(b"x" * 100)
    # epub (4) + cover (5) + staging (3) + upload (7) + cache (2); manifests, jobs and the catalogue are not binaries.
    assert library.storage(tmp_path)["used_bytes"] == 21


def test_cleanup_measures_the_library_once_not_once_per_edition(tmp_path, monkeypatch):
    for _ in range(30):
        identity = edition(tmp_path)
        (tmp_path / identity / f"margen-{identity}.epub").write_bytes(b"x" * 1000)
    scans, scan = [], library.binary_files
    monkeypatch.setattr(library, "binary_files", lambda root: scans.append(root) or scan(root))
    result = library.cleanup(tmp_path, limit_bytes=15_000)
    assert result["used_bytes"] <= 13_500 and len(result["removed"]) == 17
    assert len(scans) <= 3


def test_highlight_counts_per_book(tmp_path):
    library.save_inventory(tmp_path, {"device": "A", "books": [{"id": "v1", "path": "a.epub"}, {"id": "v2", "path": "b.epub"}]})
    library.save_annotations(tmp_path, [{"volume_id": "v1", "id": str(n), "text": "t"} for n in range(3)]
                             + [{"volume_id": "v3", "id": "x", "text": "t"}])
    from margen import kobo
    assert [b["highlights"] for b in kobo.overview(tmp_path)["books"]] == [3, 0]
