"""EPUB 3 reflowable. Every source keeps its own XHTML and stable provenance."""
import base64
import copy
import hashlib
import html
import io
import re
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from lxml import etree, html as lhtml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from urllib.parse import unquote
from PIL import Image, ImageDraw
from .kepub import convert as kepub_page
from .models import PublicationRequest, EditorialPlan, SCREEN_WIDTH
from .design import COVER_LABELS, section_count, cover_jpeg, cover_svg, jpeg_preview, opener_jpeg, shade, study_cover_jpeg

XHTML = "http://www.w3.org/1999/xhtml"
EPUB = "http://www.idpf.org/2007/ops"
OPF = "http://www.idpf.org/2007/opf"
DC = "http://purl.org/dc/elements/1.1/"
MD = MarkdownIt("commonmark", {"html": False, "breaks": False, "xhtmlOut": True}).enable("table")
CALLOUT = re.compile(r"^\[!([A-Za-z][\w-]{0,30})\]([-+]?)[ \t]*")
# Folded callouts of these kinds hide an answer: it waits at the end of the note.
ANSWER_KINDS = {"question", "help", "faq", "answer", "success", "check", "done"}
QUESTION_KINDS = {"question", "help", "faq"}
# «Ver la respuesta» as a title says nothing once the answer is open.
SEE_ANSWER = re.compile(r"^\s*ver\s+(?:la\s+|a\s+)?(?:respuesta|resposta|soluci)", re.I)
# Raw HTML stays disabled; these two are the only markup study notes rely on outside code.
INLINE = re.compile(r"<br\s*/?>|==(?=\S)([^=\n]+?)(?<=\S)==", re.I)
CSS = """
body { font-family:serif; line-height:1.5; margin:5%; color:#1b2426; }
h1,h2,h3,.eyebrow,.source { font-family:sans-serif; line-height:1.2; }
h1,h2,h3 { page-break-inside:avoid; page-break-after:avoid; }
h1 { font-size:2em; margin:0.3em 0 0.7em; }
h2 { font-size:1.35em; margin-top:1.5em; }
.eyebrow { color:#a33d27; text-transform:uppercase; letter-spacing:0.12em; font-size:0.8em; }
.cover { margin:0; text-align:center; }
.cover img { width:100%; max-height:100%; }
img { max-width:100%; height:auto; }
p.figure { text-align:center; text-indent:0; margin:1em 0; page-break-inside:avoid; }
p, li { orphans:2; widows:2; }
.article + .article { margin-top:2.5em; padding-top:1em; border-top:1px solid #aaa; }
body.opener-page { margin:0; padding:0; }
.opener { margin:0; padding:0; text-align:center; }
.opener img { display:block; width:100%; height:auto; margin:0 auto; }
blockquote { border-left:3px solid #a33d27; margin:1em 0; padding:0.3em 1em; }
pre { font-size:0.8em; white-space:pre-wrap; overflow-wrap:anywhere; padding:0.8em; border:1px solid #b7b7b7; }
code { font-family:monospace; overflow-wrap:anywhere; }
table { border-collapse:collapse; width:100%; font-size:0.85em; }
td,th { border-bottom:1px solid #aaa; padding:0.4em; text-align:left; }
a { color:inherit; } hr { border:0; border-top:1px solid #aaa; }
.study-aids { border-top:2px solid #777; margin-top:2em; padding-top:1em; }
blockquote.callout { border-left:0.3em solid #256c70; background:#eef5f5; margin:1em 0; padding:0.5em 0.9em; page-break-inside:avoid; }
blockquote.callout-success, blockquote.callout-check, blockquote.callout-done { border-left-color:#2f7d32; background:#eef6ee; }
blockquote.callout-warning, blockquote.callout-caution, blockquote.callout-attention, blockquote.callout-important,
blockquote.callout-danger, blockquote.callout-error, blockquote.callout-failure { border-left-color:#a33d27; background:#f8eeeb; }
blockquote.callout-question, blockquote.callout-help, blockquote.callout-faq { border-left-color:#3d5aa3; background:#eef1f8; }
p.callout-title { font-family:sans-serif; font-weight:bold; margin:0 0 0.4em; text-indent:0; }
.pregunta { margin:0.9em 0 0.4em; }
p.ver { font-family:sans-serif; font-size:0.9em; margin:0.2em 0 0.9em; text-indent:0; }
.soluciones h2 { page-break-before:always; }
.solucion { border-top:1px solid #bbb; padding-top:0.5em; margin-top:0.9em; }
p.sol-num { font-family:sans-serif; font-weight:bold; text-indent:0; }
p.volver { font-family:sans-serif; font-size:0.9em; text-align:right; text-indent:0; }
mark { background:#fff1a8; color:inherit; }
body.study { font-family:sans-serif; line-height:1.6; }
.study h2 { border-bottom:1px solid #94b4b4; padding-bottom:0.35em; }
.study .eyebrow { color:#256c70; }
.study blockquote { border-left-color:#256c70; }
body.retro90 { font-family:sans-serif; color:#16272e; background:#fffdf7; line-height:1.5; }
.retro90 h1 { font-family:sans-serif; color:#053c60; text-transform:uppercase; font-weight:bold; border-bottom:0.18em solid #31a99d; padding-bottom:0.35em; }
.retro90 h2 { font-family:sans-serif; color:#b82c22; border:0; padding:0; }
.retro90 h3 { color:#245d31; }
.retro90 .eyebrow { display:block; background:#b8e4da; color:#053c60; font-weight:bold; padding:0.6em 0.75em; letter-spacing:0.025em; }
.retro90 blockquote { background:#eee8f5; border:0; border-left:0.3em solid #593577; padding:0.7em; }
.retro90 pre { background:#edf5ed; border:1px solid #508b65; }
.retro90 th { background:#0d6669; color:#fff; }
.retro90 nav > ol > li { margin-bottom:1.2em; padding-left:0.25em; }
.retro90 nav > ol > li > a { color:#053c60; font-weight:bold; }
.illustration { display:block; margin:1.5em 0; padding:0; height:auto; }
.illustration-image { display:block; margin:0; padding:0; page-break-inside:avoid; }
.illustration-image img { display:block; max-width:100%; width:100%; height:auto; margin:0 auto; border:0; }
.illustration-caption-box { display:block; clear:both; height:auto; page-break-inside:avoid; margin:0.25em 0 0; padding:0.65em 0.75em; background:#eef7f1; border-left:0.25em solid #31a99d; }
p.illustration-caption { display:block; height:auto; font-family:sans-serif; font-size:1em; line-height:1.5em; margin:0; padding:0; text-indent:0; text-align:left; white-space:normal; }
.retro90 p.retro-figure { font-family:sans-serif; font-size:0.8em; line-height:1.4; text-align:center; text-indent:0; margin:1.2em 0; page-break-inside:avoid; }
.retro90 p.retro-figure img { max-width:100%; height:auto; }
.retro90 .retro-label { color:#b82c22; font-weight:bold; letter-spacing:0.1em; }
.retro90 .article-meta { font-family:sans-serif; font-size:0.75em; color:#455563; margin-bottom:1.5em; }
.notebook .figure-label { font-family:sans-serif; font-size:0.8em; color:#475a60; }
.notebook .ai-made { font-family:sans-serif; font-size:0.8em; color:#475a60; border-left:0.2em solid #94b4b4; padding-left:0.6em; }
.notebook .block-intro { font-size:1.1em; }
.notebook dt { font-family:sans-serif; font-weight:bold; margin-top:0.9em; page-break-after:avoid; }
.notebook dd { margin:0.2em 0 0 1em; }
.notebook .see { font-size:0.85em; color:#475a60; }
.notebook p.subtitle { font-family:sans-serif; font-size:1.05em; color:#475a60; }
.notebook p.seccion { font-family:sans-serif; font-weight:bold; color:#256c70; margin:1em 0 0.2em; }
.portada-interior { text-align:center; padding-top:20%; }
.portada-interior .codigo { font-family:sans-serif; font-size:1.4em; font-weight:bold; letter-spacing:0.15em; color:#256c70; }
.indice p.parte { font-family:sans-serif; font-weight:bold; font-size:1.1em; margin:1em 0 0.3em; }
.indice ul { padding-left:1.1em; }
.indice li.tema { font-weight:bold; margin-top:0.6em; }
.indice li.tema li { font-weight:normal; }
.indice li.sec { list-style:none; font-style:italic; color:#475a60; font-size:0.9em; margin-top:0.3em; }
"""


LABELS = {
    "es": {"cover": "Portada", "aids": "Apoyos de estudio · IA", "illustration": "Ilustración",
           "adapted": "Texto adaptado con IA a partir de la nota original.", "issue": "En este número",
           "toc": "Índice", "image": "Imagen", "no_description": "sin descripción",
           "block": "Bloque", "in_block": "En este bloque", "presentation": "Presentación", "organization": "Cómo se organiza",
           "key_points": "Puntos clave", "glossary": "Glosario", "figures": "Índice de figuras", "figure": "Figura",
           "see": "Ver", "notes": ("nota", "notas"), "ai_made": "Elaborado con IA a partir de tus notas.",
           "solutions": "Soluciones", "solution": "Solución", "see_solution": "Ver solución", "back": "← Volver a la pregunta",
           "part": "Parte", "topic": "Tema",
           "index": "Índice", "how_to": "Cómo usar este libro", "book": "Cuaderno de estudio", "review": "Repaso",
           "generated": "Generado con Prelo a partir de tu vault el {date}.",
           "how_to_text": {
               "intro": "El libro está ordenado en <strong>{parts}</strong> y <strong>{topics}</strong>{final}. Cada tema empieza con una portada que resume lo que contiene y sigue siempre el mismo orden:",
               "parts": ("parte", "partes"), "topics": ("tema", "temas"), "plus_final": ", más el repaso final",
               "kinds": {"resumen": "empieza siempre por aquí. Es lo que tienes que saber del tema.",
                         "autoevaluacion": "cuestionarios para comprobar lo aprendido.",
                         "entender": "las prácticas explicadas paso a paso y con palabras sencillas.",
                         "practicas": "las guías y entregas tal como se hicieron.",
                         "consultar": "los apuntes completos. No hace falta leerlos enteros: úsalos para profundizar en lo que el resumen no aclare."},
               "final": "La última parte, <strong>Repaso final</strong>, trae {contents}.",
               "articles": {"chuleta": "la chuleta", "glosario": "el glosario", "simulacro": "el simulacro"}, "and": " y ",
               "review": "Esta edición de repaso solo lleva resúmenes, autoevaluación y el repaso final; los apuntes y las prácticas están en el cuaderno completo.",
               "solutions": "<h2>Las soluciones</h2><p>En cuestionarios y repasos, cada pregunta tiene un enlace <em>«Ver solución →»</em>. Intenta responder primero; al tocar el enlace saltas a la solución, al final de la misma nota, y <em>«← Volver a la pregunta»</em> te devuelve donde estabas.</p>",
               "provenance": "<h2>Procedencia</h2><p>Cada capítulo es una nota de tu vault, sin reescribir. Los enlaces entre notas solo funcionan si la nota de destino está en este libro; si no, aparece el texto sin enlace.</p>"},
           "sections": {"resumen": "Resumen para el examen", "autoevaluacion": "Autoevaluación", "entender": "Para entender la práctica",
                        "practicas": "Prácticas y entregas", "consultar": "Para consultar", "chuleta": "Chuleta final",
                        "glosario": "Glosario", "simulacro": "Simulacro final"},
           "callouts": {"note": "Nota", "info": "Información", "tip": "Consejo", "hint": "Consejo", "success": "Correcto",
                        "check": "Correcto", "done": "Hecho", "question": "Pregunta", "help": "Pregunta", "faq": "Pregunta",
                        "warning": "Atención", "caution": "Atención", "attention": "Atención", "important": "Importante",
                        "abstract": "Resumen", "summary": "Resumen", "tldr": "Resumen", "example": "Ejemplo",
                        "quote": "Cita", "cite": "Cita", "danger": "Peligro", "error": "Error", "failure": "Error",
                        "bug": "Error", "todo": "Pendiente"}},
    "gl": {"cover": "Portada", "aids": "Apoios de estudo · IA", "illustration": "Ilustración",
           "adapted": "Texto adaptado con IA a partir da nota orixinal.", "issue": "Neste número",
           "toc": "Índice", "image": "Imaxe", "no_description": "sen descrición",
           "block": "Bloque", "in_block": "Neste bloque", "presentation": "Presentación", "organization": "Como se organiza",
           "key_points": "Puntos clave", "glossary": "Glosario", "figures": "Índice de figuras", "figure": "Figura",
           "see": "Ver", "notes": ("nota", "notas"), "ai_made": "Elaborado con IA a partir das túas notas.",
           "solutions": "Solucións", "solution": "Solución", "see_solution": "Ver solución", "back": "← Volver á pregunta",
           "part": "Parte", "topic": "Tema",
           "index": "Índice", "how_to": "Como usar este libro", "book": "Caderno de estudo", "review": "Repaso",
           "generated": "Xerado con Prelo a partir do teu vault o {date}.",
           "how_to_text": {
               "intro": "O libro está ordenado en <strong>{parts}</strong> e <strong>{topics}</strong>{final}. Cada tema comeza cunha portada que resume o que contén e segue sempre a mesma orde:",
               "parts": ("parte", "partes"), "topics": ("tema", "temas"), "plus_final": ", máis o repaso final",
               "kinds": {"resumen": "comeza sempre por aquí. É o que tes que saber do tema.",
                         "autoevaluacion": "cuestionarios para comprobar o aprendido.",
                         "entender": "as prácticas explicadas paso a paso e con palabras sinxelas.",
                         "practicas": "as guías e entregas tal como se fixeron.",
                         "consultar": "os apuntamentos completos. Non fai falta lelos enteiros: úsaos para afondar no que o resumo non aclare."},
               "final": "A última parte, <strong>Repaso final</strong>, trae {contents}.",
               "articles": {"chuleta": "a chuleta", "glosario": "o glosario", "simulacro": "o simulacro"}, "and": " e ",
               "review": "Esta edición de repaso só leva resumos, autoavaliación e o repaso final; os apuntamentos e as prácticas están no caderno completo.",
               "solutions": "<h2>As solucións</h2><p>Nos cuestionarios e repasos, cada pregunta ten unha ligazón <em>«Ver solución →»</em>. Tenta responder primeiro; ao tocar a ligazón saltas á solución, ao final da mesma nota, e <em>«← Volver á pregunta»</em> lévate de volta.</p>",
               "provenance": "<h2>Procedencia</h2><p>Cada capítulo é unha nota do teu vault, sen reescribir. As ligazóns entre notas só funcionan se a nota de destino está neste libro; se non, aparece o texto sen ligazón.</p>"},
           "sections": {"resumen": "Resumo para o exame", "autoevaluacion": "Autoavaliación", "entender": "Para entender a práctica",
                        "practicas": "Prácticas e entregas", "consultar": "Para consultar", "chuleta": "Chuleta final",
                        "glosario": "Glosario", "simulacro": "Simulacro final"},
           "callouts": {"note": "Nota", "info": "Información", "tip": "Consello", "hint": "Consello", "success": "Correcto",
                        "check": "Correcto", "done": "Feito", "question": "Pregunta", "help": "Pregunta", "faq": "Pregunta",
                        "warning": "Atención", "caution": "Atención", "attention": "Atención", "important": "Importante",
                        "abstract": "Resumo", "summary": "Resumo", "tldr": "Resumo", "example": "Exemplo",
                        "quote": "Cita", "cite": "Cita", "danger": "Perigo", "error": "Erro", "failure": "Erro",
                        "bug": "Erro", "todo": "Pendente"}},
}
# Below roughly one e-reader page of text a note shares its file with its
# neighbours instead of opening a new, mostly blank page.
SHORT_NOTE = 1500


# Alt texts that only say "an image" make no caption.
GENERIC_ALT = re.compile(r"^(esquema o captura|imagen|imaxe|image|captura|esquema|figura|\d+(x\d+)?)?$|\.(png|jpe?g|gif|webp)$", re.I)
PIXEL_WIDTH = 640


def lossless_png(raw: bytes) -> bytes:
    """WebP is not reliably shown by e-reader engines; PNG keeps every pixel."""
    with Image.open(io.BytesIO(raw)) as image:
        output = io.BytesIO()
        image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def reading_image(raw: bytes, media_type: str):
    """Cuaderno de unidad: every picture at most as wide as the reader's screen, so a whole unit
    stays a light book. WebP becomes PNG, which e-reader engines show reliably; GIFs stay as they are."""
    if media_type == "image/gif":
        return raw, media_type
    with Image.open(io.BytesIO(raw)) as source:
        source.load()
        if source.width <= SCREEN_WIDTH and media_type != "image/webp":
            return raw, media_type
        picture = source if source.mode in {"RGB", "RGBA", "L", "LA"} else source.convert(
            "RGBA" if source.mode in {"P", "PA"} and "transparency" in source.info or source.mode == "PA" else "RGB")
        if picture.width > SCREEN_WIDTH:
            picture = picture.resize((SCREEN_WIDTH, max(1, round(picture.height * SCREEN_WIDTH / picture.width))), Image.LANCZOS)
    output = io.BytesIO()
    if media_type == "image/jpeg":
        picture.convert("RGB").save(output, format="JPEG", quality=88, optimize=True)
        return output.getvalue(), "image/jpeg"
    picture.save(output, format="PNG", optimize=True)
    if picture.mode == "RGB" and picture.getcolors(256) is None:
        # Screenshots: a 256-colour palette usually weighs far less and reads the same on e-ink.
        palette = io.BytesIO()
        picture.quantize(256, method=Image.Quantize.MEDIANCUT).save(palette, format="PNG", optimize=True)
        if palette.tell() < output.tell():
            output = palette
    return output.getvalue(), "image/png"


def retro_image(raw: bytes, media_type: str):
    """Revista 90's: the original picture inside a bevelled 16-bit console frame painted
    around it. Small pictures first grow by a whole factor with nearest neighbour, so the
    reader shows crisp pixels instead of a blur; wider ones narrow to the reader's screen.
    Animated GIFs stay as they are."""
    if media_type == "image/gif":
        return raw, media_type
    with Image.open(io.BytesIO(raw)) as source:
        source.load()
        picture = source.convert("RGB")
    upscaled = picture.width < PIXEL_WIDTH
    if upscaled:
        factor = min(4, -(-PIXEL_WIDTH // picture.width))
        picture = picture.resize((picture.width * factor, picture.height * factor), Image.NEAREST)
    elif picture.width > SCREEN_WIDTH:
        picture = picture.resize((SCREEN_WIDTH, max(1, round(picture.height * SCREEN_WIDTH / picture.width))), Image.LANCZOS)
    mat, bevel = frame_sizes(picture.width)
    edge = mat + bevel
    framed = Image.new("RGB", (picture.width + 2 * edge, picture.height + 2 * edge), "#fffdf7")
    w, h = framed.size
    draw = ImageDraw.Draw(framed)
    # Light top-left and dark bottom-right faces, like a raised 16-bit button.
    draw.polygon([(0, 0), (w, 0), (w - bevel, bevel), (bevel, bevel), (bevel, h - bevel), (0, h)], fill="#6fd0c4")
    draw.polygon([(w, 0), (w, h), (0, h), (bevel, h - bevel), (w - bevel, h - bevel), (w - bevel, bevel)], fill="#053c60")
    draw.rectangle([0, 0, w - 1, h - 1], outline="#021d2e", width=max(1, bevel // 4))
    framed.paste(picture, (edge, edge))
    output = io.BytesIO()
    if media_type == "image/jpeg" and not upscaled:
        framed.save(output, format="JPEG", quality=92, optimize=True)
        return output.getvalue(), "image/jpeg"
    framed.save(output, format="PNG", optimize=True)
    if framed.getcolors(256) is None:
        # Screenshots and photos: a 256-colour palette usually weighs far less.
        palette = io.BytesIO()
        framed.quantize(256, method=Image.Quantize.MEDIANCUT).save(palette, format="PNG", optimize=True)
        if palette.tell() < output.tell():
            output = palette
    return output.getvalue(), "image/png"


def frame_sizes(width: int):
    """(mat, bevel) in pixels around a picture of this width."""
    return max(6, round(width * 0.025)), max(6, round(width * 0.02))


def retro_frames(body: str) -> str:
    """Revista 90's: a figure number under each note image, in the same paragraph so that
    image and label are one unbreakable two-line block (orphans and widows of 2)."""
    content = lhtml.fragment_fromstring(body or "<p/>", create_parent="div")
    for number, node in enumerate(content.xpath(".//p[@class='figure']"), 1):
        node.set("class", "retro-figure")
        alt = (node[0].get("alt") or "").strip()
        node[0].tail = None
        etree.SubElement(node, "br")
        label = etree.SubElement(node, "span")
        label.set("class", "retro-label")
        label.text = f"FIG. {number:02d}"
        if not GENERIC_ALT.search(alt):
            label.tail = " · " + alt
    return "".join(etree.tostring(n, encoding="unicode", method="xml") for n in content)


def clean_markdown(text):
    text = text.lstrip("\ufeff")
    if text.startswith("---\n") or text.startswith("---\r\n"):
        text = re.sub(r"\A---\r?\n.*?\r?\n---(?:\r?\n|$)", "", text, count=1, flags=re.S)
    return text


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def xhtml(title, body, body_class="", language="es"):
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="{XHTML}" xmlns:epub="{EPUB}" lang="{language}" xml:lang="{language}">
<head><title>{html.escape(title)}</title><link rel="stylesheet" type="text/css" href="../style.css"/></head>
<body class="{body_class}">{body}</body></html>"""


def callouts(tokens, names):
    """Obsidian callouts (`> [!type]- Title`) become boxes with a title line. Folded questions and
    answers are marked for `solutions`; other folded callouts are shown open where they were written."""
    for index, token in enumerate(tokens):
        if token.type != "paragraph_open" or index < 1 or tokens[index - 1].type != "blockquote_open":
            continue
        inline = tokens[index + 1]
        first = inline.children[0] if inline.children else None
        match = CALLOUT.match(first.content) if first is not None and first.type == "text" else None
        if not match:
            continue
        kind = match[1].lower()
        first.content = first.content[match.end():]
        children = inline.children
        cut = next((n for n, c in enumerate(children) if c.type in {"softbreak", "hardbreak"}), len(children))
        title, body = children[:cut], children[cut + 1:]
        untitled = not "".join(c.content for c in title).strip() and len(title) <= 1
        if untitled:
            title = [Token("text", "", 0, content=names.get(kind, kind.capitalize()))]
        tokens[index - 1].attrSet("class", f"callout callout-{kind}")
        if match[2] == "-" and kind in ANSWER_KINDS:
            tokens[index - 1].attrSet("data-answer", "untitled" if untitled else "titled")
        token.attrSet("class", "callout-title")
        inline.children = title
        if body:
            # The body after the title line opens its own paragraph, as Obsidian shows it.
            tokens.insert(index + 3, Token("paragraph_close", "p", -1, block=True))
            tokens.insert(index + 3, Token("inline", "", 0, children=body, content=""))
            tokens.insert(index + 3, Token("paragraph_open", "p", 1, block=True))
    return tokens


def solutions(fragment, source_id, labels):
    """Folded questions and answers: «Ver solución N →» where they were written and the answer
    at the end of the note, with «← Volver a la pregunta». Answers nested inside one stay open."""
    found = [n for n in fragment.xpath(".//blockquote[@data-answer]") if not n.xpath("ancestor::blockquote[@data-answer]")]
    if found:
        box = etree.SubElement(fragment, "div")
        box.set("class", "soluciones")
        etree.SubElement(box, "h2").text = labels["solutions"]
    for number, node in enumerate(found, 1):
        ask, answer = f"q_{source_id}_{number}", f"s_{source_id}_{number}"
        title, titled = node[0], node.get("data-answer") == "titled"
        kind = node.get("class").removeprefix("callout callout-")
        see = lhtml.Element("p")
        see.set("class", "ver")
        link = etree.SubElement(see, "a", href="#" + answer, id=ask)
        link.text = f"{labels['see_solution']} {number} →"
        if titled and kind in QUESTION_KINDS:
            # The question stays in view; only its answer moves.
            placeholder = lhtml.Element("div")
            placeholder.set("class", "pregunta")
            asked = etree.SubElement(etree.SubElement(placeholder, "p"), "strong")
            asked.text = title.text
            asked.extend(copy.deepcopy(child) for child in title)
            placeholder.append(see)
        else:
            placeholder = see
        if not titled or SEE_ANSWER.match(title.text_content()):
            title.text = None
            title[:] = []
        placeholder.tail = node.tail
        node.addprevious(placeholder)
        node.getparent().remove(node)
        solution = etree.SubElement(box, "div", id=answer)
        solution.set("class", "solucion")
        heading = etree.SubElement(solution, "p")
        heading.set("class", "sol-num")
        heading.text = f"{labels['solution']} {number}" + (" · " + (title.text or "") if title.text or len(title) else "")
        heading.extend(list(title))
        solution.extend(list(node)[1:])
        back = etree.SubElement(etree.SubElement(solution, "p"), "a", href="#" + ask)
        back.getparent().set("class", "volver")
        back.text = labels["back"]
    for node in fragment.xpath(".//*[@data-answer]"):
        del node.attrib["data-answer"]


def inline_marks(children):
    """`<br>` and `==marked==` in plain text; code spans are separate tokens and stay literal."""
    result = []
    for child in children:
        if child.type != "text" or not INLINE.search(child.content):
            result.append(child)
            continue
        position = 0
        for match in INLINE.finditer(child.content):
            result.append(Token("text", "", 0, content=child.content[position:match.start()]))
            if match[1] is None:
                result.append(Token("hardbreak", "br", 0))
            else:
                result.append(Token("html_inline", "", 0, content=f"<mark>{html.escape(match[1])}</mark>"))
            position = match.end()
        result.append(Token("text", "", 0, content=child.content[position:]))
    return result


def render_note(source, hrefs, assets, warnings, labels=LABELS["es"], sections=None):
    """XHTML body and normalized plain text of a note. `sections` receives its h2/h3 as
    (level, text, id); links to a section of another note are left as `margen-section:` for
    `link_sections` to resolve once every note is rendered."""
    text = clean_markdown(source.markdown)
    # Legacy/unresolved wiki references remain readable, and are reported.
    def wiki(match):
        target = match.group(2).split("|", 1)
        warnings.append(f"{source.path}: referencia sin resolver «{target[0]}».")
        return target[-1]
    tokens = callouts(MD.parse(text), labels["callouts"])
    for token in tokens:
        if token.type == "inline" and token.children:
            token.children = inline_marks(token.children)
    # Modify text tokens only; fenced code, inline code, and URLs are not wiki links.
    for token in tokens:
        for child in token.children or []:
            if child.type == "text":
                child.content = re.sub(r"(!?)\[\[([^\]]+)\]\]", wiki, child.content)
    fragment = lhtml.fragment_fromstring(MD.renderer.render(tokens, MD.options, {}), create_parent="div")
    if len(fragment) and fragment[0].tag == "h1" and normalize(fragment[0].text_content()) == normalize(source.title):
        fragment.remove(fragment[0])
    for node in fragment.xpath(".//img"):
        src = node.get("src", "")
        asset_id = src.removeprefix("margen-asset:")
        if src.startswith("margen-asset:") and asset_id in assets:
            node.set("src", "../assets/" + assets[asset_id])
        else:
            warnings.append(f"{source.path}: imagen no incluida ({src[:120]}).")
            node.tag = "span"
            node.text = f"[{labels['image']}: " + node.get("alt", labels["no_description"]) + "]"
            node.attrib.clear()
    for node in fragment.xpath(".//p[img]"):
        if len(node) == 1 and not (node.text or "").strip() and not (node[0].tail or "").strip():
            node.set("class", "figure")
    for node in fragment.xpath(".//a"):
        href = node.get("href", "")
        target, _, section = href.removeprefix("margen-note:").partition("#")
        if href.startswith("margen-note:") and target in hrefs:
            node.set("href", f"margen-section:{target}#{section}" if section else hrefs[target])
        elif not href.startswith(("https://", "http://", "mailto:")):
            node.tag = "span"
            node.attrib.clear()
            warnings.append(f"{source.path}: enlace local sin destino exportado ({href[:120]}).")
    solutions(fragment, source.id, labels)
    for i, node in enumerate(fragment.xpath(".//p | .//h1 | .//h2 | .//h3 | .//li | .//pre")):
        node.set("id", f"b_{source.id}_{i}")
    if sections is not None:
        sections.extend((int(node.tag[1]), node.text_content().strip(), node.get("id"))
                        for node in fragment.xpath("./h2 | ./h3"))
    # lxml serializes HTML entities as actual UTF-8 and void elements as XML.
    body = "".join(etree.tostring(n, encoding="unicode", method="xml") for n in fragment)
    return body, normalize(fragment.text_content())


SECTION_LINK = re.compile(r'href="margen-section:([\w-]+)#([^"]*)"')


def link_sections(page, sections, hrefs, files_of, notes, warnings):
    """Point links to a section of another note at that heading, once every note is rendered.
    A section that no longer exists sends the reader to the start of the note."""
    def resolve(match):
        target, wanted = match[1], normalize(unquote(html.unescape(match[2])).split("#")[-1])
        anchor = next((i for _, text, i in sections.get(target, []) if normalize(text) == wanted), None)
        if anchor:
            return f'href="{files_of[target]}#{anchor}"'
        warnings.append(f"{notes[target].path}: no existe el apartado «{unquote(html.unescape(match[2]))}».")
        return f'href="{hrefs[target]}"'
    return SECTION_LINK.sub(resolve, page)


def section_tree(items):
    """A note's h2 and h3, as (level, text, href), nested as index entries (title, href, children)."""
    tree = []
    for level, text, href in items:
        if level == 3 and tree:
            tree[-1][2].append((text, href, []))
        else:
            tree.append((text, href, []))
    return tree


def nav_list(entries):
    """Index entries (title, href relative to text/, children) as nested <ol> items."""
    return "".join(f'<li><a href="{href}">{html.escape(title)}</a>{"<ol>" + nav_list(children) + "</ol>" if children else ""}</li>'
                   for title, href, children in entries)


def ncx(entries, identifier, title):
    """The same index as an NCX, which Kobo's reader uses for a kepub's table of contents."""
    order, depth = [0], [1]

    def points(items, level):
        depth[0] = max(depth[0], level)
        result = ""
        for label, href, children in items:
            order[0] += 1
            result += (f'<navPoint id="np{order[0]}" playOrder="{order[0]}"><navLabel><text>{html.escape(label)}</text></navLabel>'
                       f'<content src="text/{html.escape(href, quote=True)}"/>{points(children, level + 1)}</navPoint>')
        return result
    body = points(entries, 1)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
            f'<head><meta name="dtb:uid" content="{identifier}"/><meta name="dtb:depth" content="{depth[0]}"/>'
            f'<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>'
            f'<docTitle><text>{html.escape(title)}</text></docTitle><navMap>{body}</navMap></ncx>')


def how_to_use(book, labels):
    """«Cómo usar este libro»: how the parts, topics and sections of this book read, and where the answers wait."""
    words = labels["how_to_text"]
    final = [s.kind for part in book.parts if part.final_review for topic in part.topics for s in topic.sections]
    kinds = {s.kind for part in book.parts if not part.final_review for topic in part.topics for s in topic.sections}
    topics = sum(len(part.topics) for part in book.parts if not part.final_review)
    order = "".join(f'<li><strong>{labels["sections"][kind]}</strong>: {words["kinds"][kind]}</li>'
                    for kind in ("resumen", "autoevaluacion", "entender", "practicas", "consultar") if kind in kinds)
    closing = [words["articles"][kind] for kind in dict.fromkeys(final)]
    joined = closing[0] if len(closing) == 1 else ", ".join(closing[:-1]) + words["and"] + closing[-1] if closing else ""
    return (f'<h1>{labels["how_to"]}</h1><p>{words["intro"].format(parts=counted(len(book.parts), words["parts"]), topics=counted(topics, words["topics"]), final=words["plus_final"] if final else "")}</p>'
            + (f"<ol>{order}</ol>" if order else "")
            + (f'<p>{words["final"].format(contents=joined)}</p>' if final else "")
            + (f'<p>{words["review"]}</p>' if book.edition == "review" else "")
            + words["solutions"] + words["provenance"])


def number_figures(body, figures, file, title, labels):
    """Cuaderno de unidad: each picture gets its number under it and an entry in the figure index.
    A picture whose description is only a file name takes the name of the section it illustrates."""
    content = lhtml.fragment_fromstring(body or "<p/>", create_parent="div")
    section = ""
    for node in content.iter("h2", "h3", "img"):
        if node.tag != "img":
            section = node.text_content().strip()
            continue
        if not node.get("src", "").startswith("../assets/"):
            continue
        number = len(figures) + 1
        node.set("id", f"fig_{number}")
        alt = " ".join((node.get("alt") or "").split())
        described = not GENERIC_ALT.search(alt)
        caption = alt if described else section or title
        figures.append((number, caption if caption != title else "", f"{file}#fig_{number}", title))
        parent = node.getparent()
        if parent.tag == "p" and parent.get("class") == "figure":
            etree.SubElement(parent, "br")
            label = etree.SubElement(parent, "span")
            label.set("class", "figure-label")
            label.text = f"{labels['figure']} {number}" + (f" · {alt}" if described else "")
    return "".join(etree.tostring(n, encoding="unicode", method="xml") for n in content)


def ai_made(labels):
    return f'<p class="ai-made">{labels["ai_made"]}</p>'


def paragraphs(text):
    return "".join(f"<p>{html.escape(' '.join(p.split()))}</p>" for p in re.split(r"\n\s*\n", text) if p.strip())


def counted(number, words):
    return f"{number} {words[0] if number == 1 else words[1]}"


def edition_filename(edition_id, kepub=False):
    """margen-<id>.epub, or margen-<id>.kepub.epub so the Kobo opens it with its own engine."""
    return f"margen-{edition_id}{'.kepub' if kepub else ''}.epub"


def build_epub(request: PublicationRequest, plan: EditorialPlan, edition_id: str, directory: Path, illustrations=None):
    plan.verify_visuals(request)
    illustrations = illustrations or []
    if request.artwork == "generated" and {v["id"] for v in illustrations} != {v.id for v in plan.visuals}:
        raise ValueError("Faltan ilustraciones de la edición; no se generará una revista incompleta.")
    directory.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    filename = edition_filename(edition_id, request.kepub)
    warnings = []
    notes = {n.id: n for n in request.notes}
    articles = {a.source_id: a for a in plan.articles}
    extensions = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
    assets = {}
    cover_art = next((v for v in illustrations if v["placement"] == "cover"), None)
    book = request.book if request.style == "notebook" else None
    # Every cover travels as a JPEG: the Kobo shows it in its library, an SVG one depends on the reader.
    cover_file, cover_type = "cover.jpg", "image/jpeg"
    if request.style == "retro90":
        preview = cover_svg(plan, now.date().isoformat(), request.style, cover_art, request.language)
        cover = cover_jpeg(plan, now.date().isoformat(), cover_art, request.language)
    else:
        cover_words = COVER_LABELS[request.language]
        if book:
            topics = sum(len(part.topics) for part in book.parts if not part.final_review)
            count = f'{counted(topics, cover_words["topics"])} · {cover_words["review_contents" if book.edition == "review" else "full"]}'
        else:
            count = section_count(len(plan.chapters), cover_words)
        cover = study_cover_jpeg(plan.title, now.date().isoformat(), "book" if book else request.style,
                                 book.code if book else "", book.motto if book and book.motto else plan.subtitle,
                                 book.color if book else "", count, bool(book and book.edition == "review"), request.language)
        preview = jpeg_preview(cover, f'{cover_words["book" if book else request.style]} · {plan.title}')
    style = CSS
    if book and book.color:
        dark = shade(book.color, 0.6)
        style += (f".notebook .eyebrow, .notebook p.seccion, .portada-interior .codigo, .indice p.parte a {{ color:{dark}; }}\n"
                  f".study h2 {{ border-bottom-color:{book.color}; }}\n")
    files = {"EPUB/style.css": style, "EPUB/" + cover_file: cover}
    manifest_items = [
        ("css", "style.css", "text/css", ""),
        ("cover-image", cover_file, cover_type, "cover-image"),
        ("cover", "text/cover.xhtml", "application/xhtml+xml", ""),
        ("nav", "text/nav.xhtml", "application/xhtml+xml", "nav"),
    ]
    files["EPUB/text/cover.xhtml"] = xhtml(plan.title, f'<img src="../{cover_file}" alt="{LABELS[request.language]["cover"]}"/>',
                                           "cover", request.language)
    notebook = request.style == "notebook"
    page_class = "study notebook" if notebook else request.style
    for asset in request.assets:
        data, media_type = base64.b64decode(asset.data), asset.media_type
        if notebook:
            data, media_type = reading_image(data, media_type)
        elif media_type == "image/webp":
            data, media_type = lossless_png(data), "image/png"
        if request.style == "retro90":
            data, media_type = retro_image(data, media_type)
        assets[asset.id] = asset.id + "." + extensions[media_type]
        files["EPUB/assets/" + assets[asset.id]] = data
        manifest_items.append(("a_" + asset.id, "assets/" + assets[asset.id], media_type, ""))
    labels = LABELS[request.language]
    openers = {}
    for illustration in illustrations:
        source_id = illustration["source_ids"][0]
        if illustration["placement"] == "inside" and not illustration.get("anchor_heading") and source_id not in openers:
            openers[source_id] = illustration
    for illustration in illustrations:
        # Opening art only appears composed into its opener page.
        if illustration["placement"] == "cover" or illustration in openers.values():
            continue
        image_file = "art/" + illustration["id"] + ".jpg"
        files["EPUB/" + image_file] = base64.b64decode(illustration["data"], validate=True)
        manifest_items.append(("art_" + illustration["id"], image_file, "image/jpeg", ""))
    entries = []
    for index, chapter in enumerate(plan.chapters, 1):
        for source_id in chapter.source_ids:
            note = notes[source_id]
            article = articles.get(source_id)
            reading = note.model_copy(update={"markdown": article.markdown}) if article and request.writing_mode != "original" else note
            text = clean_markdown(reading.markdown) + (article.aids if article else "")
            # A book gives every note its own file, as a chapter of its section.
            short = (not book and source_id not in openers and "margen-asset:" not in text and len(text) < SHORT_NOTE
                     and not any(v["source_ids"][0] == source_id for v in illustrations if v["placement"] == "inside"))
            # Rewritten articles may carry a title in the edition's language.
            shown = article.title.strip() if article and article.title.strip() and request.writing_mode != "original" else note.title
            entries.append({"index": index, "chapter": chapter, "id": source_id, "note": note, "title": shown,
                            "reading": reading, "article": article, "short": short})
    # Consecutive short notes share one file; each keeps its own anchor and provenance.
    groups = []
    for entry in entries:
        # A notebook block opens on its own page, so its notes never share a file with another block.
        if entry["short"] and groups and groups[-1][0]["short"] and not (notebook and groups[-1][0]["chapter"] is not entry["chapter"]):
            groups[-1].append(entry)
        else:
            groups.append([entry])
    hrefs, files_of = {}, {}
    for group in groups:
        file = f"n_{group[0]['id']}.xhtml"
        for position, entry in enumerate(group):
            files_of[entry["id"]] = file
            hrefs[entry["id"]] = file if position == 0 else f"{file}#n_{entry['id']}"
    opener_hrefs = {source_id: f"o_{source_id}.xhtml" for source_id in openers}
    source_map, spine, toc, headings = [], ["cover", "nav"], {}, {}
    titles = {entry["id"]: entry["title"] for entry in entries}
    numbers = {id(chapter): number for number, chapter in enumerate(plan.chapters, 1)}
    # Frames pair with chapters by position; verify_blocks checked they match.
    frames = {id(chapter): block for chapter, block in zip(plan.chapters, plan.frame.blocks)} if plan.frame else {}
    figures, head, tail = [], [], []
    # A book's chapters are its topics, in order: each knows its part and each note its section.
    placed = [(number, part, topic) for number, part in enumerate(book.parts, 1) for topic in part.topics] if book else []
    where = {id(chapter): place for chapter, place in zip(plan.chapters, placed)}
    section_of = {i: section for _, _, topic in placed for section in topic.sections for i in section.source_ids}
    parts_toc = {}

    def section_label(section):
        return labels["sections"][section.kind] + (f" · {section.detail}" if section.detail else "")

    def open_topic(chapter):
        """Topic opener, after its part's opener when the part starts: what the topic holds, section by section."""
        number, frame = numbers[id(chapter)], frames.get(id(chapter))
        part_number, part, topic = where[id(chapter)]
        if part_number not in parts_toc:
            topics = [(numbers[id(c)], where[id(c)][2]) for c in plan.chapters if where[id(c)][0] == part_number]
            items = "".join(f'<li><a href="tema-{n}.xhtml">{labels["topic"]} {n} · {html.escape(t.title)}</a></li>' for n, t in topics)
            add_page(f"parte-{part_number}", part.title, f'<p class="eyebrow">{labels["part"]} {part_number}</p>'
                     f'<h1>{html.escape(part.title)}</h1><ol>{items}</ol>')
            parts_toc[part_number] = [f'{labels["part"]} {part_number} · {part.title}', f"parte-{part_number}.xhtml", []]
        intro = f'<div class="block-intro">{paragraphs(frame.intro)}</div>{ai_made(labels)}' if frame and frame.intro.strip() else ""
        subtitle = f'<p class="subtitle">{html.escape(topic.subtitle)}</p>' if topic.subtitle else ""
        lists = "".join(f'<p class="seccion">{html.escape(section_label(section))}</p><ol>'
                        + "".join(f'<li><a href="{hrefs[i]}">{html.escape(titles[i])}</a></li>' for i in section.source_ids) + "</ol>"
                        for section in topic.sections)
        add_page(f"tema-{number}", topic.title, f'<p class="eyebrow">{labels["topic"]} {number}</p>'
                 f'<h1>{html.escape(topic.title)}</h1>{subtitle}{intro}{lists}')
        toc[id(chapter)] = [f'{labels["topic"]} {number} · {topic.title}', f"tema-{number}.xhtml", []]
        parts_toc[part_number][2].append(id(chapter))

    def add_page(name, title, body):
        files[f"EPUB/text/{name}.xhtml"] = xhtml(title, body, page_class, request.language)
        manifest_items.append((name, f"text/{name}.xhtml", "application/xhtml+xml", ""))
        spine.append(name)

    def open_block(chapter):
        """Block opener: what the block holds and, with the AI frame, what it teaches."""
        if book:
            return open_topic(chapter)
        number, frame = numbers[id(chapter)], frames.get(id(chapter))
        intro = f'<div class="block-intro">{paragraphs(frame.intro)}</div>{ai_made(labels)}' if frame and frame.intro.strip() else ""
        items = "".join(f'<li><a href="{hrefs[i]}">{html.escape(titles[i])}</a></li>' for i in chapter.source_ids)
        add_page(f"bloque-{number}", chapter.title, f'<p class="eyebrow">{labels["block"]} {number}</p>'
                 f'<h1>{html.escape(chapter.title)}</h1>{intro}<h2>{labels["in_block"]}</h2><ol>{items}</ol>')
        toc[id(chapter)] = [chapter.title, f"bloque-{number}.xhtml", []]

    def close_block(chapter):
        number, frame = numbers[id(chapter)], frames.get(id(chapter))
        if not frame or not frame.key_points:
            return
        points = "".join(f"<li>{html.escape(point)}</li>" for point in frame.key_points)
        add_page(f"clave-{number}", labels["key_points"], f'<p class="eyebrow">{labels["topic" if book else "block"]} {number} · {html.escape(chapter.title)}</p>'
                 f'<h1>{labels["key_points"]}</h1>{ai_made(labels)}<ul>{points}</ul>')
        toc[id(chapter)][2].append((labels["key_points"], f"clave-{number}.xhtml", []))

    current = None
    for group in groups:
        if notebook and group[0]["chapter"] is not current:
            if current is not None:
                close_block(current)
            current = group[0]["chapter"]
            open_block(current)
        sections = []
        for entry in group:
            note, article, chapter, source_id = entry["note"], entry["article"], entry["chapter"], entry["id"]
            body, plain = render_note(entry["reading"], hrefs, assets, warnings, labels, headings.setdefault(source_id, []))
            if article and article.aids:
                aid_note = note.model_copy(update={"id": note.id + "_aids", "markdown": article.aids})
                aids_body, aids_plain = render_note(aid_note, hrefs, assets, warnings, labels)
                body += f'<div class="study-aids"><h2>{labels["aids"]}</h2>' + aids_body + '</div>'
                plain += " " + aids_plain
            relevant = [v for v in illustrations if v["placement"] == "inside" and v["source_ids"][0] == source_id
                        and v is not openers.get(source_id)]
            if relevant:
                content = lhtml.fragment_fromstring(body or "<p/>", create_parent="div")
                for visual in relevant:
                    # Older EPUB engines may treat HTML5 figure/figcaption as inline.
                    # Classic block elements keep each caption's line boxes independent
                    # from padding and allow reader font-size overrides to reflow.
                    figure = lhtml.fragment_fromstring(
                        f'<div class="illustration"><div class="illustration-image">'
                        f'<img src="../art/{visual["id"]}.jpg" alt="{html.escape(visual["concept"], quote=True)}"/></div>'
                        f'<div class="illustration-caption-box"><p class="illustration-caption">'
                        f'{labels["illustration"]}: {html.escape(visual["caption"] or visual["concept"])}</p></div></div>')
                    heading = next((h for h in content.xpath(".//h1 | .//h2 | .//h3")
                                    if normalize(h.text_content()) == normalize(visual.get("anchor_heading", ""))), None)
                    if heading is not None:
                        heading.addnext(figure)
                    else:
                        content.insert(0, figure)
                body = "".join(etree.tostring(n, encoding="unicode", method="xml") for n in content)
            if request.style == "retro90":
                body = retro_frames(body)
            if notebook:
                body = number_figures(body, figures, files_of[source_id], entry["title"], labels)
            intro = ""
            if source_id in openers:
                # The art opens the article on its own page; its caption leads the text.
                visual = openers[source_id]
                intro += (f'<div class="illustration-caption-box"><p class="illustration-caption">'
                         f'{labels["illustration"]}: {html.escape(visual["caption"] or visual["concept"])}</p></div>')
            if request.writing_mode != "original":
                intro += f'<p class="article-meta">{labels["adapted"]}</p>'
            eyebrow = (f'{labels["topic"]} {numbers[id(chapter)]} · {chapter.title} · {section_label(section_of[source_id])}' if book
                       else f'{entry["index"]:02d} / {chapter.title}')
            sections.append(f'<div class="article" id="n_{source_id}"><p class="eyebrow">{html.escape(eyebrow)}</p>'
                            f'<h1>{html.escape(entry["title"])}</h1>{intro}{body}</div>')
            if source_id in openers:
                opener, picture = f"text/o_{source_id}.xhtml", f"art/o_{source_id}.jpg"
                files["EPUB/" + picture] = opener_jpeg(eyebrow, entry["title"], base64.b64decode(openers[source_id]["data"], validate=True))
                manifest_items.append(("art_o_" + source_id, picture, "image/jpeg", ""))
                files["EPUB/" + opener] = xhtml(entry["title"], f'<div class="opener"><img src="../{picture}" alt="{html.escape(entry["title"], quote=True)}"/></div>',
                    request.style + " opener-page", request.language)
                manifest_items.append(("o_" + source_id, opener, "application/xhtml+xml", ""))
                spine.append("o_" + source_id)
            source_map.append({
                "id": note.id, "path": note.path, "title": note.title, "href": "text/" + files_of[source_id],
                "anchor": f"n_{source_id}",
                "sha256": note.original_sha256 or hashlib.sha256(note.markdown.encode()).hexdigest(),
                "text": plain, "chapter": chapter.title, "adapted": request.writing_mode != "original",
            })
            target = opener_hrefs.get(source_id, hrefs[source_id])
            # Study editions also list each note's sections; a magazine keeps its index short.
            contents = section_tree([(level, text, f"{files_of[source_id]}#{anchor}") for level, text, anchor in headings[source_id]]
                                    ) if request.style != "retro90" else []
            toc.setdefault(id(chapter), [chapter.title, target, []])[2].append((entry["title"], target, contents))
        href = "text/" + files_of[group[0]["id"]]
        files["EPUB/" + href] = xhtml(group[0]["title"], "".join(sections), page_class, request.language)
        manifest_items.append(("n_" + group[0]["id"], href, "application/xhtml+xml", ""))
        spine.append("n_" + group[0]["id"])
    if current is not None:
        close_block(current)
    if notebook and plan.frame:
        blocks = "".join(f'<li><a href="bloque-{numbers[id(c)]}.xhtml">{html.escape(c.title)}</a> · {counted(len(c.source_ids), labels["notes"])}</li>'
                         for c in plan.chapters)
        add_page("presentacion", labels["presentation"], f'<h1>{labels["presentation"]}</h1>{ai_made(labels)}'
                 f'{paragraphs(plan.frame.presentation)}<h2>{labels["organization"]}</h2><ol>{blocks}</ol>')
        # The presentation opens the book, right after its index.
        spine.insert(2, spine.pop())
        head.append((labels["presentation"], "presentacion.xhtml", []))
    if notebook and plan.frame and plan.frame.glossary:
        terms = "".join(f'<dt>{html.escape(e.term)}</dt><dd>{html.escape(e.definition)} <span class="see">{labels["see"]}: '
                        + ", ".join(f'<a href="{hrefs[i]}">{html.escape(titles[i])}</a>' for i in e.source_ids if i in hrefs)
                        + "</span></dd>" for e in plan.frame.glossary)
        add_page("glosario", labels["glossary"], f'<h1>{labels["glossary"]}</h1>{ai_made(labels)}<dl>{terms}</dl>')
        tail.append((labels["glossary"], "glosario.xhtml", []))
    if figures:
        items = "".join(f'<li><a href="{href}">{labels["figure"]} {number}{" · " + html.escape(caption) if caption else ""} · {html.escape(title)}</a></li>'
                        for number, caption, href, title in figures)
        add_page("figuras", labels["figures"], f'<h1>{labels["figures"]}</h1><ol>{items}</ol>')
        tail.append((labels["figures"], "figuras.xhtml", []))
    for name in [n for n in files if n.startswith("EPUB/text/n_")]:
        files[name] = link_sections(files[name], headings, hrefs, files_of, notes, warnings)
    if book:
        # A book opens like the reference notebooks: cover, title page, printed index and how to use it.
        date = now.strftime("%d/%m/%Y")
        add_page("titulo", plan.title, '<div class="portada-interior">' + (f'<p class="codigo">{html.escape(book.code)}</p>' if book.code else "")
                 + f'<h1>{html.escape(plan.title)}</h1>' + (f'<p>{html.escape(book.motto)}</p>' if book.motto else "")
                 + f'<hr/><p>{labels["book"]}{" · " + labels["review"] if book.edition == "review" else ""}</p>'
                 f'<p>{labels["generated"].format(date=date)}</p></div>')
        printed, number = "", 0
        for part_number, part in enumerate(book.parts, 1):
            printed += f'<p class="parte"><a href="parte-{part_number}.xhtml">{labels["part"]} {part_number} · {html.escape(part.title)}</a></p><ul>'
            for topic in part.topics:
                number += 1
                printed += f'<li class="tema"><a href="tema-{number}.xhtml">{labels["topic"]} {number} · {html.escape(topic.title)}</a><ul>'
                for section in topic.sections:
                    printed += f'<li class="sec">{html.escape(section_label(section))}</li>' + "".join(
                        f'<li><a href="{hrefs[i]}">{html.escape(titles[i])}</a></li>' for i in section.source_ids)
                printed += "</ul></li>"
            printed += "</ul>"
        add_page("indice", labels["index"], f'<div class="indice"><h1>{labels["index"]}</h1>{printed}</div>')
        add_page("uso", labels["how_to"], how_to_use(book, labels))
        front = ["cover", "titulo", "indice", "uso"]
        # The navigation document stays in the manifest; the printed index replaces it in reading order.
        spine[:] = front + [name for name in spine if name not in front and name != "nav"]
        head[:0] = [(labels["index"], "indice.xhtml", []), (labels["how_to"], "uso.xhtml", [])]
        # A book nests its topics inside their parts.
        body = [(title, target, [toc[c] for c in chapters]) for title, target, chapters in parts_toc.values()]
    else:
        body = list(toc.values())
    entries = head + body + tail
    files["EPUB/text/nav.xhtml"] = xhtml(labels["toc"],
        f'<p class="eyebrow">{labels["issue"]}</p><h1>{html.escape(plan.title)}</h1>'
        f'<p>{html.escape(plan.subtitle)}</p><nav epub:type="toc" id="toc"><h2>{labels["toc"]}</h2><ol>'
        + nav_list(entries) + "</ol></nav>", page_class, request.language)
    files["EPUB/toc.ncx"] = ncx(entries, "urn:uuid:" + edition_id, plan.title)
    manifest_items.append(("ncx", "toc.ncx", "application/x-dtbncx+xml", ""))
    package = etree.Element(f"{{{OPF}}}package", nsmap={None: OPF}, version="3.0",
                            attrib={"unique-identifier": "pub-id", "xml:lang".replace("xml:", "{http://www.w3.org/XML/1998/namespace}"): request.language})
    metadata = etree.SubElement(package, "metadata", nsmap={"dc": DC})
    for name, value in [("identifier", "urn:uuid:" + edition_id), ("title", plan.title), ("language", request.language), ("creator", "Prelo")]:
        el = etree.SubElement(metadata, f"{{{DC}}}{name}")
        el.text = value
        if name == "identifier":
            el.set("id", "pub-id")
    etree.SubElement(metadata, "meta", property="dcterms:modified").text = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    etree.SubElement(metadata, "meta", name="cover", content="cover-image")
    manifest = etree.SubElement(package, "manifest")
    for id_, href, mime, properties in manifest_items:
        attrs = {"id": id_, "href": href, "media-type": mime}
        if properties:
            attrs["properties"] = properties
        etree.SubElement(manifest, "item", **attrs)
    spine_el = etree.SubElement(package, "spine", toc="ncx")
    kobo_spans = {}
    if request.kepub:
        for name in [n for n in files if n.startswith("EPUB/text/") and n not in {"EPUB/text/cover.xhtml", "EPUB/text/nav.xhtml"}]:
            files[name], owners = kepub_page(files[name])
            if owners:
                kobo_spans[name.removeprefix("EPUB/")] = owners
    for id_ in spine:
        etree.SubElement(spine_el, "itemref", idref=id_)
    files["EPUB/package.opf"] = etree.tostring(package, encoding="utf-8", xml_declaration=True)
    files["META-INF/container.xml"] = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""
    with zipfile.ZipFile(directory / filename, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for name, value in files.items():
            archive.writestr(name, value, compress_type=zipfile.ZIP_DEFLATED)
    (directory / "cover.svg").write_text(preview)
    return {
        "id": edition_id, "filename": filename, "created_at": now.isoformat(),
        "title": plan.title, "subtitle": plan.subtitle, "style": request.style,
        "writing_mode": request.writing_mode, "study_aids": request.study_aids,
        "language": request.language, "preserve_order": request.preserve_order,
        "ai_used": request.use_ai or bool(illustrations), "plan": plan.model_dump(), "sources": source_map,
        "book": book.model_dump() if book else None,
        "format": "kepub" if request.kepub else "epub", "kobo_spans": kobo_spans,
        "folder": request.folder, "replaces": request.replaces or None,
        "artwork": [{k: v.get(k) for k in ["id", "placement", "source_ids", "concept", "description", "caption", "anchor_heading", "cache_hit"]}
                    for v in illustrations],
        "warnings": list(dict.fromkeys(warnings)),
    }
