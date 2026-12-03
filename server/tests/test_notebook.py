"""Cuaderno de unidad: a whole folder as one study book, in blocks, with its figures and an optional AI frame."""
import base64
import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from lxml import etree
from PIL import Image

from margen import editor
from margen.app import app
from margen.highlights import resolve
from margen.models import Highlight

TOKEN = "notebook-" + "x" * 32
AUTH = {"Authorization": "Bearer " + TOKEN}
X = {"x": "http://www.w3.org/1999/xhtml"}
OPF = {"o": "http://www.idpf.org/2007/opf"}


def png(width, height, colour="#4a7"):
    output = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode()


def note(identifier, title, block, markdown):
    return {"id": identifier, "title": title, "path": f"u/{block}/{identifier}.md", "block": block, "markdown": markdown}


SUMMARY = "# Resumen EC2\n\nLa instancia arranca desde una AMI.\n\n## Lo esencial\n\nUna AMI es una plantilla.\n\n![Pasted image 2024.webp](margen-asset:photo)\n"
THEORY = ("# Apuntes 1\n\n## Orientarse\n\nEl comando `pwd` muestra la carpeta actual.\n\n### Rutas\n\nRelativas y absolutas.\n\n"
          "## Diagrama\n\n![Esquema](margen-asset:diagram)\n\n![Cómo viaja una petición al balanceador](margen-asset:photo)\n")
PRACTICE = "# Apuntes 2\n\n## Permisos\n\n`chmod 640` deja leer al grupo.\n"
NOTES = [note("r1", "Resumen EC2", "Resúmenes", SUMMARY),
         note("t1", "Apuntes 1", "Teoría", THEORY),
         note("t2", "Apuntes 2", "Teoría", PRACTICE)]
ASSETS = [{"id": "photo", "media_type": "image/png", "data": png(2528, 1000)},
          {"id": "diagram", "media_type": "image/png", "data": png(800, 400, "#fff")}]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MARGEN_DATA", str(tmp_path))
    monkeypatch.setenv("MARGEN_TOKEN", TOKEN)
    return TestClient(app)


def publish(client, **extra):
    body = {"title": "Recursos en la nube", "style": "notebook", "preserve_order": True, "notes": NOTES, "assets": ASSETS, **extra}
    response = client.post("/v1/publications", headers=AUTH, json=body)
    assert response.status_code == 201, response.text
    record = response.json()
    epub = zipfile.ZipFile(io.BytesIO(client.get(f"/v1/publications/{record['id']}/epub", headers=AUTH).content))
    return record, epub


def page(epub, name):
    return etree.fromstring(epub.read("EPUB/text/" + name))


def target(epub, href):
    file, _, anchor = href.partition("#")
    document = page(epub, file)
    return document.xpath(f"//*[@id='{anchor}']")[0] if anchor else document


def spine(epub):
    package = etree.fromstring(epub.read("EPUB/package.opf"))
    items = {i.get("id"): i.get("href") for i in package.xpath("//o:item", namespaces=OPF)}
    return [items[r.get("idref")].removeprefix("text/") for r in package.xpath("//o:itemref", namespaces=OPF)]


def text(element):
    return " ".join("".join(element.itertext()).split())


def test_a_notebook_reads_block_by_block_with_every_note_and_section_in_the_index(client):
    _, epub = publish(client)
    order = spine(epub)
    assert order[:2] == ["cover.xhtml", "nav.xhtml"]
    reading = [name for name in order[2:]]
    assert reading.index("bloque-1.xhtml") < reading.index("n_r1.xhtml") < reading.index("bloque-2.xhtml")
    assert reading.index("bloque-2.xhtml") < reading.index("n_t1.xhtml") and reading[-1] == "figuras.xhtml"
    assert not {"presentacion.xhtml", "glosario.xhtml"} & set(reading)
    toc = page(epub, "nav.xhtml").xpath("//x:nav/x:ol", namespaces=X)[0]
    assert [text(a) for a in toc.xpath("x:li/x:a", namespaces=X)] == ["Resúmenes", "Teoría", "Índice de figuras"]
    theory = toc.xpath("x:li[x:a[.='Teoría']]", namespaces=X)[0]
    assert [text(a) for a in theory.xpath("x:ol/x:li/x:a", namespaces=X)] == ["Apuntes 1", "Apuntes 2"]
    first = theory.xpath("x:ol/x:li[x:a[.='Apuntes 1']]", namespaces=X)[0]
    assert [text(a) for a in first.xpath("x:ol/x:li/x:a", namespaces=X)] == ["Orientarse", "Diagrama"]
    assert first.xpath(".//x:li[x:a[.='Orientarse']]/x:ol/x:li/x:a", namespaces=X)[0].text == "Rutas"
    opener = page(epub, "bloque-2.xhtml")
    assert text(opener.xpath("//x:h1", namespaces=X)[0]) == "Teoría"
    links = opener.xpath("//x:li/x:a", namespaces=X)
    assert [text(a) for a in links] == ["Apuntes 1", "Apuntes 2"]
    assert text(target(epub, links[1].get("href")).xpath(".//x:h1", namespaces=X)[-1]) == "Apuntes 2"


def test_note_bodies_are_kept_as_written(client):
    _, epub = publish(client)
    body = text(page(epub, "n_t1.xhtml"))
    assert "El comando pwd muestra la carpeta actual." in body and "Relativas y absolutas." in body
    assert "IA" not in body


def test_every_figure_is_numbered_and_listed_where_it_appears(client):
    _, epub = publish(client)
    figures = page(epub, "figuras.xhtml").xpath("//x:li/x:a", namespaces=X)
    assert [text(a) for a in figures] == [
        "Figura 1 · Lo esencial · Resumen EC2",
        "Figura 2 · Diagrama · Apuntes 1",
        "Figura 3 · Cómo viaja una petición al balanceador · Apuntes 1"]
    picture = target(epub, figures[1].get("href"))
    assert picture.tag == f"{{{X['x']}}}img"
    assert "Figura 2" in text(picture.getparent())


def test_notebook_pictures_are_narrowed_to_the_reader_before_counting(client):
    wide = [{"id": f"w{n}", "media_type": "image/png", "data": png(4000, 3000, f"#{n}{n}{n}")} for n in range(9)]
    markdown = "# Galería\n\n" + "\n\n".join(f"![Foto {n}](margen-asset:w{n})" for n in range(9))
    gallery = [note("g", "Galería", "Fotos", markdown)]
    record, epub = publish(client, notes=gallery, assets=wide)
    pictures = [name for name in epub.namelist() if name.startswith("EPUB/assets/")]
    assert len(pictures) == 9
    with Image.open(io.BytesIO(epub.read(pictures[0]))) as image:
        assert image.size == (1264, 948)
    study = client.post("/v1/publications", headers=AUTH, json={"style": "study", "notes": gallery, "assets": wide})
    assert study.status_code == 422 and "80 megapíxeles" in study.text


def test_a_notebook_never_rewrites_or_illustrates_notes(client):
    for extra in [{"writing_mode": "narrative"}, {"study_aids": "practice"}, {"artwork": "generated"}]:
        response = client.post("/v1/publications", headers=AUTH, json={"style": "notebook", "notes": NOTES, "assets": ASSETS, **extra})
        assert response.status_code == 422, extra


def test_a_highlight_in_a_notebook_returns_to_its_note(client):
    record, _ = publish(client)
    highlight = Highlight(id="h", volume_id=record["filename"], content_id="text/n_t2.xhtml#b_t2_1",
                          text="chmod 640 deja leer al grupo.")
    assert resolve(highlight, {record["id"]: record})["source"]["path"] == "u/Teoría/t2.md"


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setattr(editor, "ai_available", lambda: True)
    calls = []

    def frame(payload, order=None):
        return {"title": "Recursos de computación", "subtitle": "Linux y AWS para el examen",
                "presentation": "La unidad recorre Linux y AWS.\n\nEmpieza por los resúmenes.",
                "blocks": [{"title": b["title"], "intro": f"Entrada de {b['title']}.",
                            "key_points": [f"Clave de {b['title']}."],
                            "order": (order or {}).get(b["title"], [n["id"] for n in b["notes"]])}
                           for b in payload["blocks"]]}

    def study(payload):
        return {"notes": [{"source_id": n["id"], "key_points": [f"Punto de {n['id']}."],
                           "terms": [{"term": "AMI", "definition": "Plantilla de arranque de una instancia."}]
                           if n["id"] in {"r1", "t1"} else [{"term": "chmod", "definition": "Cambia los permisos."}]}
                          for n in payload["notes"]]}

    def install(order=None):
        def complete(stage, instructions, payload, schema):
            calls.append((stage, payload))
            return frame(payload, order) if stage == "frame" else study(payload)
        monkeypatch.setattr(editor, "complete", complete)
        return calls
    return install


def test_the_ai_frame_presents_the_unit_and_closes_each_block_without_touching_notes(client, ai):
    calls = ai()
    record, epub = publish(client, use_ai=True)
    assert {stage for stage, _ in calls} == {"study", "frame"}
    assert record["title"] == "Recursos en la nube"
    order = spine(epub)
    assert order[2] == "presentacion.xhtml" and order[-2:] == ["glosario.xhtml", "figuras.xhtml"]
    assert order.index("n_t1.xhtml") < order.index("clave-2.xhtml") < order.index("glosario.xhtml")
    presentation = text(page(epub, "presentacion.xhtml"))
    assert "La unidad recorre Linux y AWS." in presentation and "Elaborado con IA" in presentation
    assert "Entrada de Teoría." in text(page(epub, "bloque-2.xhtml"))
    assert "Clave de Teoría." in text(page(epub, "clave-2.xhtml")) and "Elaborado con IA" in text(page(epub, "clave-2.xhtml"))
    glossary = page(epub, "glosario.xhtml")
    terms = [text(t) for t in glossary.xpath("//x:dt", namespaces=X)]
    assert terms == ["AMI", "chmod"]
    ami = glossary.xpath("//x:dd", namespaces=X)[0]
    assert [text(a) for a in ami.xpath(".//x:a", namespaces=X)] == ["Resumen EC2", "Apuntes 1"]
    assert "Elaborado con IA" in text(glossary)
    assert "Elaborado con IA" not in text(page(epub, "n_t1.xhtml"))
    nav = page(epub, "nav.xhtml")
    assert [text(a) for a in nav.xpath("//x:nav/x:ol/x:li/x:a", namespaces=X)] == [
        "Presentación", "Resúmenes", "Teoría", "Glosario", "Índice de figuras"]
    assert "Puntos clave" in [text(a) for a in nav.xpath("//x:li[x:a[.='Teoría']]/x:ol/x:li/x:a", namespaces=X)]
    assert record["ai_used"] is True


def test_the_ai_reads_each_note_in_parts_and_never_receives_it_whole_when_large(client, ai, monkeypatch):
    monkeypatch.setenv("AI_STUDY_CHARS", "2000")
    calls = ai()
    large = note("big", "Apuntes largos", "Teoría", "# Apuntes largos\n\n" + "\n\n".join(f"## Parte {n}\n\n" + "Frase de estudio. " * 60 for n in range(6)))
    publish(client, use_ai=True, notes=[large], assets=[])
    parts = [p for stage, p in calls if stage == "study"]
    assert len(parts) >= 3 and all(sum(len(n["markdown"]) for n in p["notes"]) <= 2100 for p in parts)
    frame = next(p for stage, p in calls if stage == "frame")
    assert frame["blocks"][0]["notes"][0]["key_points"].count("Punto de big.") == 1


def test_the_ai_orders_notes_only_when_the_folder_has_no_study_route(client, ai):
    ai(order={"Teoría": ["t2", "t1"]})
    _, routed = publish(client, use_ai=True)
    assert [text(a) for a in page(routed, "bloque-2.xhtml").xpath("//x:li/x:a", namespaces=X)] == ["Apuntes 1", "Apuntes 2"]
    _, free = publish(client, use_ai=True, preserve_order=False)
    assert [text(a) for a in page(free, "bloque-2.xhtml").xpath("//x:li/x:a", namespaces=X)] == ["Apuntes 2", "Apuntes 1"]


def test_an_ai_frame_that_moves_a_note_to_another_block_is_rejected(client, ai):
    ai(order={"Teoría": ["t1", "t2", "r1"]})
    response = client.post("/v1/publications", headers=AUTH, json={
        "style": "notebook", "use_ai": True, "notes": NOTES, "assets": ASSETS})
    assert response.status_code == 422 and "bloque" in response.text


def test_a_notebook_draft_keeps_its_folder_and_the_cover_names_the_notebook(client):
    payload = {"id": "c0ffee00-0000-4000-8000-000000000001", "style": "notebook", "folder": "Máster/MP5161",
               "use_ai": True, "paths": [f"Máster/MP5161/{n}.md" for n in range(150)]}
    assert client.post("/v1/drafts", headers=AUTH, json=payload).status_code == 200
    draft = client.get("/v1/drafts", headers=AUTH).json()[0]
    assert draft["folder"] == "Máster/MP5161" and draft["style"] == "notebook" and len(draft["paths"]) == 150
    record, epub = publish(client)
    preview = client.get(f"/v1/publications/{record['id']}/cover", headers=AUTH).text
    assert "CUADERNO DE UNIDAD" in preview and "EPUB/cover.jpg" in epub.namelist() and record["style"] == "notebook"


def picture(fmt, size, mode="RGB"):
    output = io.BytesIO()
    Image.new(mode, size, (20, 120, 90, 128) if mode == "RGBA" else (20, 120, 90)).save(output, format=fmt)
    return base64.b64encode(output.getvalue()).decode()


def test_notebook_pictures_keep_their_kind_and_webp_becomes_png(client):
    assets = [{"id": "w", "media_type": "image/webp", "data": picture("WEBP", (300, 200))},
              {"id": "t", "media_type": "image/png", "data": picture("PNG", (2000, 500), "RGBA")},
              {"id": "j", "media_type": "image/jpeg", "data": picture("JPEG", (3000, 1500))}]
    markdown = "# Tipos\n\n" + "\n\n".join(f"![{a['id']}](margen-asset:{a['id']})" for a in assets)
    _, epub = publish(client, notes=[note("k", "Tipos", "Fotos", markdown)], assets=assets)
    stored = {name.rsplit("/", 1)[1]: Image.open(io.BytesIO(epub.read(name))) for name in epub.namelist() if name.startswith("EPUB/assets/")}
    assert stored["w.png"].size == (300, 200)
    assert stored["t.png"].size == (1264, 316) and stored["t.png"].mode == "RGBA"
    assert stored["j.jpg"].size == (1264, 632)


def test_a_block_title_retouched_by_the_ai_keeps_the_folder_name(client, monkeypatch):
    monkeypatch.setattr(editor, "ai_available", lambda: True)
    def complete(stage, instructions, payload, schema):
        if stage == "study":
            return {"notes": [{"source_id": n["id"], "key_points": ["Punto."], "terms": []} for n in payload["notes"]]}
        return {"title": "T", "subtitle": "S", "presentation": "P", "blocks": [
            {"title": b["title"].replace("Resúmenes", "Resumenes"), "intro": "Entrada.", "key_points": ["Clave."],
             "order": [n["id"] for n in b["notes"]]} for b in payload["blocks"]]}
    monkeypatch.setattr(editor, "complete", complete)
    _, epub = publish(client, use_ai=True)
    assert text(page(epub, "bloque-1.xhtml").xpath("//x:h1", namespaces=X)[0]) == "Resúmenes"
    assert "Entrada." in text(page(epub, "bloque-1.xhtml"))
