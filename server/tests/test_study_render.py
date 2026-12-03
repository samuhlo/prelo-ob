"""Obsidian study notes read on the Kobo as they read in Obsidian: callouts, breaks, marks and section links."""
import io
import zipfile
import pytest
from fastapi.testclient import TestClient
from lxml import etree, html as lhtml
from margen.app import app

TOKEN = "study-render-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
X = {"x": "http://www.w3.org/1999/xhtml"}
QUIZ = """# Cuestionario

## Pregunta 1

¿Qué limita la capacidad deseada?

> [!success]- Respuesta correcta: **b**
> **Correcta: b.** La deseada no supera la máxima.
>
> **Idea clave:** `mínima ≤ deseada ≤ máxima`.

> [!tip]
> Repasa el grupo de destino.

> [!question]- ¿Qué servicio añade instancias?
> **Auto Scaling**, según la demanda.

> [!tip]- Pista plegada
> Piensa en la demanda.

> [!success] Comprobado
> Visible desde el principio.

```text
> [!success] literal en un bloque de código
==literal==
```

| Servicio | Uso |
|---|---|
| EC2<br>EBS | cómputo<br/>disco |

Lo esencial es ==el grupo de destino== y no `==código==`.

Ver [el paso](margen-note:b#Paso%202) y [la nota](margen-note:b) y [un apartado perdido](margen-note:b#No%20existe).
"""
GUIDE = """# Guía

Introducción.

## Paso 1

Lanza la instancia.

## Paso 2

Crea la AMI.

### Detalle

Etiqueta la imagen.
"""


@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    client = TestClient(app)
    response = client.post("/v1/publications", headers=AUTH, json={"title": "Unidad", "notes": [
        {"id": "a", "title": "Cuestionario", "path": "u/cuestionario.md", "markdown": QUIZ},
        {"id": "b", "title": "Guía", "path": "u/guia.md", "markdown": GUIDE}]})
    assert response.status_code == 201, response.text
    record = response.json()
    epub = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{record['id']}/epub", headers=AUTH).content))
    return record, epub


def page(epub, name):
    return etree.fromstring(epub.read("EPUB/text/" + name))


def text(node):
    return " ".join("".join(node.itertext()).split())


def test_callouts_read_as_boxes_and_folded_ones_that_are_not_answers_stay_open(book):
    _, epub = book
    quiz = page(epub, "n_a.xhtml")
    tip, folded_tip, shown = quiz.xpath("//x:blockquote[contains(@class,'callout')]", namespaces=X)
    assert text(tip.xpath("x:p[@class='callout-title']", namespaces=X)[0]) == "Consejo"
    assert folded_tip.get("class") == "callout callout-tip" and "Piensa en la demanda." in text(folded_tip)
    # An answer callout that is not folded was meant to be seen: it stays where it is.
    assert shown.get("class") == "callout callout-success" and "Visible desde el principio." in text(shown)
    assert not shown.xpath("ancestor::x:div[@class='soluciones']", namespaces=X)
    code = "".join(quiz.xpath("//x:pre", namespaces=X)[0].itertext())
    assert "> [!success] literal" in code and "==literal==" in code


def test_folded_answers_wait_at_the_end_of_the_note_with_links_both_ways(book):
    record, epub = book
    quiz = page(epub, "n_a.xhtml")
    asks = quiz.xpath("//x:a[starts-with(.,'Ver solución')]", namespaces=X)
    assert [(a.text, a.get("id"), a.get("href")) for a in asks] == [
        ("Ver solución 1 →", "q_a_1", "#s_a_1"), ("Ver solución 2 →", "q_a_2", "#s_a_2")]
    # A folded question keeps the question in view; only its answer moves.
    question = asks[1].getparent().getparent()
    assert "¿Qué servicio añade instancias?" in text(question) and "Auto Scaling" not in text(question)
    solutions = quiz.xpath("//x:div[@class='soluciones']", namespaces=X)
    assert len(solutions) == 1 and text(solutions[0].xpath("x:h2", namespaces=X)[0]) == "Soluciones"
    before = text(quiz.xpath("//x:body", namespaces=X)[0]).split("Soluciones")[0]
    assert "Correcta: b." not in before and "Auto Scaling" not in before
    first, second = solutions[0].xpath("x:div[@class='solucion']", namespaces=X)
    assert first.get("id") == "s_a_1" and second.get("id") == "s_a_2"
    assert text(first.xpath("x:p[@class='sol-num']", namespaces=X)[0]) == "Solución 1 · Respuesta correcta: b"
    assert first.xpath("x:p[@class='sol-num']/x:strong", namespaces=X)
    assert "Correcta: b." in text(first) and "Idea clave" in text(first) and "[!success]" not in text(first)
    assert text(second.xpath("x:p[@class='sol-num']", namespaces=X)[0]) == "Solución 2 · ¿Qué servicio añade instancias?"
    back = first.xpath(".//x:a[@href='#q_a_1']", namespaces=X)
    assert back and back[0].text == "← Volver a la pregunta"
    # The solutions stay part of their note: a highlight there still finds it.
    volume = f"file:///mnt/onboard/{record['filename']}"
    found = TestClient(app).post("/v1/highlights/resolve", headers=AUTH, json={"highlights": [{
        "id": "h", "volume_id": volume, "content_id": volume + "#(0)",
        "start_path": "EPUB/text/n_a.xhtml#point(/1/4/1/9/2:3)", "text": "La deseada no supera la máxima."}]}).json()
    assert found["highlights"][0]["source"]["id"] == "a"
    assert first.xpath(".//*[starts-with(@id,'b_a_')]", namespaces=X)


def test_solutions_speak_the_edition_language():
    from margen.epub import LABELS, render_note
    from margen.models import Source
    note = Source(id="q", path="q.md", title="Q", markdown="> [!faq]-\n> Resposta.\n")
    body, _ = render_note(note, {}, {}, [], LABELS["gl"])
    assert "Ver solución 1 →" in body and "Solucións" in body and "← Volver á pregunta" in body
    assert lhtml.fragment_fromstring(body, create_parent="div").xpath(".//p[@class='sol-num']")[0].text == "Solución 1"


def test_line_breaks_and_marks_render_outside_code(book):
    _, epub = book
    quiz = page(epub, "n_a.xhtml")
    cells = quiz.xpath("//x:td", namespaces=X)
    assert [len(c.xpath("x:br", namespaces=X)) for c in cells] == [1, 1]
    assert "<br" not in "".join(quiz.xpath("//x:td//text()", namespaces=X))
    assert [m.text for m in quiz.xpath("//x:mark", namespaces=X)] == ["el grupo de destino"]
    assert quiz.xpath("//x:code[.='==código==']", namespaces=X)


def target(epub, href):
    """The element a link in the book points at: its file, or the element with its anchor."""
    file, _, anchor = href.partition("#")
    document = page(epub, file)
    return document.xpath(f"//*[@id='{anchor}']", namespaces=X)[0] if anchor else document


def test_links_reach_the_linked_section(book):
    record, epub = book
    links = {a.text: a.get("href") for a in page(epub, "n_a.xhtml").xpath("//x:a", namespaces=X)}
    assert target(epub, links["el paso"]).text == "Paso 2"
    note = target(epub, links["la nota"])
    assert note.get("id") == "n_b" or note.xpath("//x:h1[.='Guía']", namespaces=X)
    assert links["un apartado perdido"] == links["la nota"]
    assert any("No existe" in warning for warning in record["warnings"])


def test_the_table_of_contents_reaches_each_section_of_a_note(book):
    _, epub = book
    nav = page(epub, "nav.xhtml")
    guide = nav.xpath("(//x:li[x:a[.='Guía']])[last()]", namespaces=X)[0]
    sections = guide.xpath("x:ol/x:li/x:a", namespaces=X)
    assert [a.text for a in sections] == ["Paso 1", "Paso 2"]
    assert guide.xpath(".//x:li[x:a[.='Paso 2']]/x:ol/x:li/x:a", namespaces=X)[0].text == "Detalle"
    assert target(epub, sections[1].get("href")).text == "Paso 2"
