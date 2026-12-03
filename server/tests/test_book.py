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
    assert spine(epub) == ["cover.xhtml", "titulo.xhtml", "indice.xhtml", "uso.xhtml", "parte-1.xhtml", "tema-1.xhtml", "n_r1.xhtml", "n_q1.xhtml", "n_a1.xhtml",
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
    parts = toc.xpath("x:li", namespaces=X)[2:]
    assert [p.xpath("x:a", namespaces=X)[0].text for p in toc.xpath("x:li", namespaces=X)[:2]] == ["Índice", "Cómo usar este libro"]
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


NCX = {"n": "http://www.daisy.org/z3986/2005/ncx/"}


def test_a_book_opens_with_a_jpeg_cover_a_title_page_a_printed_index_and_how_to_use_it(client):
    record, epub = publish(client)
    package = etree.fromstring(epub.read("EPUB/package.opf"))
    cover = package.xpath("//o:item[@properties='cover-image']", namespaces=OPF)[0]
    assert (cover.get("href"), cover.get("media-type")) == ("cover.jpg", "image/jpeg")
    from PIL import Image
    assert Image.open(io.BytesIO(epub.read("EPUB/cover.jpg"))).size == (1264, 1680)
    # The library preview in Obsidian is the same picture.
    preview = client.get(f"/v1/publications/{record['id']}/cover", headers=AUTH)
    assert preview.headers["content-type"].startswith("image/svg+xml") and b"data:image/jpeg;base64," in preview.content
    order = spine(epub)
    assert order[:5] == ["cover.xhtml", "titulo.xhtml", "indice.xhtml", "uso.xhtml", "parte-1.xhtml"] and "nav.xhtml" not in order
    title = page(epub, "titulo.xhtml")
    assert [words(n) for n in title.xpath("//x:p[@class='codigo'] | //x:h1", namespaces=X)] == ["SRV01", "Servidores de ejemplo"]
    assert "Servidores y copias" in words(title)
    index = page(epub, "indice.xhtml")
    assert [words(p) for p in index.xpath("//x:p[@class='parte']", namespaces=X)] == ["Parte 1 · Fundamentos", "Parte 2 · Repaso final"]
    first = index.xpath("//x:li[@class='tema']", namespaces=X)[0]
    assert first.xpath("x:a", namespaces=X)[0].get("href") == "tema-1.xhtml"
    assert [(li.get("class"), words(li)) for li in first.xpath("x:ul/x:li", namespaces=X)] == [
        ("sec", "Resumen para el examen"), (None, "Tema 1 · Servidores"), ("sec", "Autoevaluación"), (None, "Cuestionario de servidores"),
        ("sec", "Para consultar · apuntes"), (None, "Apuntes de servidores")]
    use = words(page(epub, "uso.xhtml"))
    # As in the reference notebooks, the final review is a part but not a topic.
    assert "2 partes y 2 temas, más el repaso final" in use and "Ver solución" in use
    assert "trae la chuleta y el simulacro" in use
    assert "Para entender la práctica" not in use  # only the sections this book has


def test_the_reader_index_is_also_an_ncx_with_parts_topics_and_notes(client):
    record, epub = publish(client)
    package = etree.fromstring(epub.read("EPUB/package.opf"))
    ncx_item = package.xpath("//o:item[@media-type='application/x-dtbncx+xml']", namespaces=OPF)[0]
    assert package.xpath("//o:spine/@toc", namespaces=OPF) == [ncx_item.get("id")]
    ncx = etree.fromstring(epub.read("EPUB/" + ncx_item.get("href")))
    assert ncx.xpath("//n:meta[@name='dtb:uid']/@content", namespaces=NCX) == ["urn:uuid:" + record["id"]]
    parts = ncx.xpath("/n:ncx/n:navMap/n:navPoint", namespaces=NCX)
    label = lambda point: point.xpath("n:navLabel/n:text", namespaces=NCX)[0].text
    assert [label(p) for p in parts] == ["Índice", "Cómo usar este libro", "Parte 1 · Fundamentos", "Parte 2 · Repaso final"]
    topic = parts[2].xpath("n:navPoint", namespaces=NCX)[0]
    assert (label(topic), topic.xpath("n:content/@src", namespaces=NCX)[0]) == ("Tema 1 · Servidores", "text/tema-1.xhtml")
    assert [label(n) for n in topic.xpath("n:navPoint", namespaces=NCX)] == ["Tema 1 · Servidores", "Cuestionario de servidores", "Apuntes de servidores"]
    orders = [int(p.get("playOrder")) for p in ncx.iter("{%s}navPoint" % NCX["n"])]
    assert orders == list(range(1, len(orders) + 1))


def test_a_review_edition_says_so_on_its_cover_and_in_how_to_use_it(client):
    review = {**BOOK, "edition": "review", "parts": [
        {"title": "Fundamentos", "topics": [
            {"title": "Servidores", "sections": [{"kind": "resumen", "source_ids": ["r1"]}, {"kind": "autoevaluacion", "source_ids": ["q1"]}]},
            {"title": "Copias", "sections": [{"kind": "resumen", "source_ids": ["r2"]}]}]},
        BOOK["parts"][1]]}
    notes = [n for n in NOTES if n["id"] in {"r1", "q1", "r2", "ch", "si"}]
    _, epub = publish(client, notes=notes, book=review, title="Servidores de ejemplo · Repaso")
    use = words(page(epub, "uso.xhtml"))
    assert "repaso" in use and "cuaderno completo" in use
    assert "REPASO" in words(page(epub, "titulo.xhtml")).upper()


def test_every_edition_carries_an_ncx_and_a_block_notebook_keeps_its_cover_and_index(client):
    response = client.post("/v1/publications", headers=AUTH, json={
        "title": "Unidad", "style": "notebook", "preserve_order": True, "notes": [{**n, "block": "Teoría"} for n in NOTES[:2]]})
    record = response.json()
    epub = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{record['id']}/epub", headers=AUTH).content))
    assert spine(epub)[:2] == ["cover.xhtml", "nav.xhtml"] and "EPUB/cover.jpg" in epub.namelist()
    assert "EPUB/toc.ncx" in epub.namelist()
    magazine = client.post("/v1/publications", headers=AUTH, json={"title": "Revista", "notes": NOTES[:1]}).json()
    epub = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{magazine['id']}/epub", headers=AUTH).content))
    assert "EPUB/toc.ncx" in epub.namelist() and "EPUB/cover.jpg" in epub.namelist()
