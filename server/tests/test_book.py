"""Receta de libro: a study book in parts, topics and sections, as the plugin resolves it from the vault."""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from margen.app import app

TOKEN = "book-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
X = {"x": "http://www.w3.org/1999/xhtml"}
OPF = {"o": "http://www.idpf.org/2007/opf"}


def note(identifier, title, body="Texto breve."):
    return {"id": identifier, "title": title, "path": f"u/{identifier}.md", "markdown": f"# {title}\n\n{body}\n"}


NOTES = [note("r1", "Tema 1 · Servidores"), note("q1", "Cuestionario de servidores"), note("a1", "Apuntes de servidores", "## Componentes\n\nCPU y memoria."),
         note("r2", "Tema 2 · Copias"), note("a2", "Apuntes de copias"), note("ch", "Chuleta final"), note("si", "Simulacro final")]
BOOK = {"code": "SRV01", "motto": "Servidores y copias", "parts": [
    {"title": "Fundamentos", "topics": [
        {"title": "Servidores", "subtitle": "UD01 · Qué es un servidor", "sections": [
            {"kind": "resumen", "source_ids": ["r1"]}, {"kind": "autoevaluacion", "source_ids": ["q1"]},
            {"kind": "consultar", "detail": "apuntes", "source_ids": ["a1"]}]},
        {"title": "Copias", "sections": [{"kind": "resumen", "source_ids": ["r2"]}, {"kind": "consultar", "source_ids": ["a2"]}]}]},
    {"title": "Repaso final", "final_review": True, "topics": [
        {"title": "Repaso final", "sections": [{"kind": "chuleta", "source_ids": ["ch"]}, {"kind": "simulacro", "source_ids": ["si"]}]}]}]}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    return TestClient(app)


def body(**extra):
    return {"title": "Servidores de ejemplo", "style": "notebook", "preserve_order": True, "notes": NOTES, "book": BOOK, **extra}


def publish(client, **extra):
    response = client.post("/v1/publications", headers=AUTH, json=body(**extra))
    assert response.status_code == 201, response.text
    record = response.json()
    epub = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{record['id']}/epub", headers=AUTH).content))
    return record, epub


def page(epub, name):
    return etree.fromstring(epub.read("EPUB/text/" + name))


def words(node):
    return " ".join("".join(node.itertext()).split())


def spine(epub):
    package = etree.fromstring(epub.read("EPUB/package.opf"))
    hrefs = {i.get("id"): i.get("href") for i in package.xpath("//o:item", namespaces=OPF)}
    return [hrefs[i.get("idref")].removeprefix("text/") for i in package.xpath("//o:itemref", namespaces=OPF)]


def test_a_book_reads_part_by_part_and_topic_by_topic_with_one_file_per_note(client):
    record, epub = publish(client)
    assert spine(epub) == ["cover.xhtml", "nav.xhtml", "parte-1.xhtml", "tema-1.xhtml", "n_r1.xhtml", "n_q1.xhtml", "n_a1.xhtml",
                           "tema-2.xhtml", "n_r2.xhtml", "n_a2.xhtml", "parte-2.xhtml", "tema-3.xhtml", "n_ch.xhtml", "n_si.xhtml"]
    part = page(epub, "parte-1.xhtml")
    assert words(part.xpath("//x:p[@class='eyebrow']", namespaces=X)[0]) == "Parte 1"
    assert [a.text for a in part.xpath("//x:li/x:a", namespaces=X)] == ["Tema 1 · Servidores", "Tema 2 · Copias"]
    topic = page(epub, "tema-1.xhtml")
    assert words(topic.xpath("//x:p[@class='eyebrow']", namespaces=X)[0]) == "Tema 1"
    assert words(topic.xpath("//x:h1", namespaces=X)[0]) == "Servidores"
    assert words(topic.xpath("//x:p[@class='subtitle']", namespaces=X)[0]) == "UD01 · Qué es un servidor"
    assert [words(s) for s in topic.xpath("//x:p[@class='seccion']", namespaces=X)] == [
        "Resumen para el examen", "Autoevaluación", "Para consultar · apuntes"]
    assert [(a.text, a.get("href")) for a in topic.xpath("//x:li/x:a", namespaces=X)] == [
        ("Tema 1 · Servidores", "n_r1.xhtml"), ("Cuestionario de servidores", "n_q1.xhtml"), ("Apuntes de servidores", "n_a1.xhtml")]
    crumb = page(epub, "n_q1.xhtml").xpath("//x:p[@class='eyebrow']", namespaces=X)[0]
    assert words(crumb) == "Tema 1 · Servidores · Autoevaluación"
    assert [s["href"] for s in record["sources"]] == ["text/n_" + n["id"] + ".xhtml" for n in NOTES]
    assert record["book"]["code"] == "SRV01"


def test_the_index_nests_parts_topics_and_notes(client):
    _, epub = publish(client)
    toc = page(epub, "nav.xhtml").xpath("//x:nav[@id='toc']/x:ol", namespaces=X)[0]
    parts = toc.xpath("x:li", namespaces=X)
    assert [p.xpath("x:a", namespaces=X)[0].text for p in parts] == ["Parte 1 · Fundamentos", "Parte 2 · Repaso final"]
    topics = parts[0].xpath("x:ol/x:li", namespaces=X)
    assert [(t.xpath("x:a", namespaces=X)[0].text, t.xpath("x:a", namespaces=X)[0].get("href")) for t in topics] == [
        ("Tema 1 · Servidores", "tema-1.xhtml"), ("Tema 2 · Copias", "tema-2.xhtml")]
    first = topics[0].xpath("x:ol/x:li", namespaces=X)
    assert [n.xpath("x:a", namespaces=X)[0].text for n in first] == ["Tema 1 · Servidores", "Cuestionario de servidores", "Apuntes de servidores"]
    assert first[2].xpath("x:ol/x:li/x:a", namespaces=X)[0].text == "Componentes"


def test_sections_and_parts_speak_the_edition_language(client):
    _, epub = publish(client, language="gl")
    topic = page(epub, "tema-1.xhtml")
    assert [words(s) for s in topic.xpath("//x:p[@class='seccion']", namespaces=X)] == [
        "Resumo para o exame", "Autoavaliación", "Para consultar · apuntes"]


def test_a_highlight_in_a_book_returns_to_its_note(client):
    record, _ = publish(client)
    volume = f"file:///mnt/onboard/{record['filename']}"
    found = client.post("/v1/highlights/resolve", headers=AUTH, json={"highlights": [{
        "id": "h", "volume_id": volume, "content_id": volume + "#(4)", "start_path": "EPUB/text/n_q1.xhtml#point(/1/4/1/3/1:2)",
        "text": "Texto breve."}]}).json()["highlights"][0]
    assert found["source"]["id"] == "q1" and found["match"] == "chapter"


@pytest.mark.parametrize("book, message", [
    ({**BOOK, "parts": BOOK["parts"][:1]}, "exactamente una vez"),
    ({**BOOK, "parts": [BOOK["parts"][1], BOOK["parts"][0]]}, "orden"),
])
def test_a_book_must_place_every_note_once_in_the_order_sent(client, book, message):
    response = client.post("/v1/publications", headers=AUTH, json=body(book=book))
    assert response.status_code == 422 and message in response.text


def test_only_a_notebook_is_a_book(client):
    response = client.post("/v1/publications", headers=AUTH, json=body(style="study"))
    assert response.status_code == 422 and "cuaderno" in response.text


def test_without_ai_a_notebook_is_limited_by_its_size_not_by_its_notes(client):
    many = [note(f"n{i}", f"Nota {i}", "x" * 5_000) for i in range(150)]
    response = client.post("/v1/publications", headers=AUTH, json={
        "title": "Grande", "style": "notebook", "preserve_order": True, "notes": many})
    assert response.status_code == 201, response.text[:300]
    with_ai = client.post("/v1/publications", headers=AUTH, json={
        "title": "Grande", "style": "notebook", "use_ai": True, "notes": many})
    assert with_ai.status_code == 422 and "600.000" in with_ai.text
    sources = client.post("/v1/sources", headers=AUTH, json={"notes": [
        {"path": f"u/n{i}.md", "sha256": "a" * 64} for i in range(150)]})
    assert sources.status_code == 200 and len(sources.json()["notes"]) == 150
