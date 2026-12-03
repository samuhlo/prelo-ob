"""Kepub: the XHTML of an EPUB as Kobo's own reading engine expects it.

Every sentence and picture goes inside <span class="koboSpan" id="kobo.P.S"> in reading order: the Kobo
uses these spans to paginate, highlight, search and keep the reading position. The body moves into
<div id="book-columns"><div id="book-inner">. A highlight in a kepub points at a span, so `add_spans`
also says where each note's article starts, by paragraph number.
"""
import re
from lxml import etree

XHTML = "http://www.w3.org/1999/xhtml"
BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "pre", "dt", "dd", "figcaption", "blockquote", "div", "caption"}
SKIP = {"script", "style", "svg", "math"}
SENTENCE = re.compile(r"(?<=[.!?…:;])\s+(?=\S)")
ARTICLE = re.compile(r"^n_(.+)$")


def local(tag):
    return tag.split("}", 1)[-1] if isinstance(tag, str) else ""


def pieces(text):
    """Sentences, each keeping the whitespace that follows it."""
    parts, last = [], 0
    for match in SENTENCE.finditer(text):
        parts.append(text[last:match.end()])
        last = match.end()
    parts.append(text[last:])
    return [part for part in parts if part]


def add_spans(document):
    """Wraps the body of an XHTML document in place. Returns [[first paragraph, note id], ...]
    for each note article met, in reading order."""
    body = document.find(f"{{{XHTML}}}body")
    if body is None:
        return []
    # paragraph, sentence, a new block waiting for its first span, the note being read
    state = {"paragraph": 0, "sentence": 0, "open": True, "owner": None}
    owners = []

    def span(text=None):
        if state["open"]:
            state["paragraph"] += 1
            state["sentence"] = 0
            state["open"] = False
        state["sentence"] += 1
        if state["owner"] and (not owners or owners[-1][1] != state["owner"]):
            owners.append([state["paragraph"], state["owner"]])
        element = etree.Element(f"{{{XHTML}}}span")
        element.set("class", "koboSpan")
        element.set("id", f"kobo.{state['paragraph']}.{state['sentence']}")
        if text is not None:
            element.text = text
        return element

    def wrap(parent, text, position):
        spans = []
        for piece in pieces(text):
            if not piece.strip():
                if spans:
                    spans[-1].tail = (spans[-1].tail or "") + piece
                continue
            spans.append(span(piece))
        for offset, element in enumerate(spans):
            parent.insert(position + offset, element)

    def walk(element):
        name = local(element.tag)
        if name in SKIP or name == "span" and element.get("class") == "koboSpan":
            return
        previous = state["owner"]
        article = ARTICLE.match(element.get("id") or "")
        if name == "div" and article and "article" in (element.get("class") or "").split():
            state["owner"] = article[1]
        if name in BLOCK:
            state["open"] = True
        if element.text and element.text.strip():
            text, element.text = element.text, None
            wrap(element, text, 0)
        for child in list(element):
            if not isinstance(child.tag, str):
                continue
            if local(child.tag) == "img":
                holder = span()
                position, tail = element.index(child), child.tail
                child.tail = None
                element.remove(child)
                holder.append(child)
                element.insert(position, holder)
                holder.tail = tail
                child = holder
            else:
                walk(child)
                if local(child.tag) in BLOCK:
                    state["open"] = True
            if child.tail and child.tail.strip():
                text, child.tail = child.tail, None
                wrap(element, text, element.index(child) + 1)
        state["owner"] = previous

    walk(body)
    columns = etree.Element(f"{{{XHTML}}}div")
    columns.set("id", "book-columns")
    inner = etree.SubElement(columns, f"{{{XHTML}}}div")
    inner.set("id", "book-inner")
    inner.text, body.text = body.text, None
    for child in list(body):
        inner.append(child)
    body.append(columns)
    return owners


def convert(page: str):
    """A page of the EPUB as a kepub page, and where each note's article starts in it."""
    document = etree.fromstring(page.encode("utf-8"))
    owners = add_spans(document)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n' + etree.tostring(document, encoding="unicode"), owners)
