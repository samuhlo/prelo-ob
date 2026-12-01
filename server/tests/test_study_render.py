"""Obsidian study notes read on the Kobo as they read in Obsidian: callouts, breaks, marks and section links."""
import io
import zipfile
import pytest
from fastapi.testclient import TestClient
from lxml import etree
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


def test_callouts_read_as_boxes_with_their_answer_and_explanation_in_place(book):
    _, epub = book
    quiz = page(epub, "n_a.xhtml")
    answer, tip = quiz.xpath("//x:blockquote[contains(@class,'callout')]", namespaces=X)
    assert answer.get("class") == "callout callout-success"
    title = answer.xpath("x:p[@class='callout-title']", namespaces=X)[0]
    assert "".join(title.itertext()) == "Respuesta correcta: b" and title.xpath("x:strong", namespaces=X)
    text = "".join(answer.itertext())
    assert "Correcta: b." in text and "Idea clave" in text and "[!success]" not in text
    assert "".join(tip.xpath("x:p[@class='callout-title']", namespaces=X)[0].itertext()) == "Consejo"
    code = "".join(quiz.xpath("//x:pre", namespaces=X)[0].itertext())
    assert "> [!success] literal" in code and "==literal==" in code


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
