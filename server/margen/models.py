import base64
import io
from PIL import Image
import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator, PrivateAttr


class Source(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    path: str = Field(min_length=1, max_length=1000)
    title: str = Field(min_length=1, max_length=200)
    markdown: str = Field(max_length=200_000)
    original_sha256: str = Field(default="", pattern=r"^([a-f0-9]{64})?$")
    # Cuaderno de unidad: the folder block the note belongs to, as shown to the reader.
    block: str = Field(default="", max_length=160)


# Kobo Libra Colour, portrait.
SCREEN_WIDTH = 1264


class Asset(BaseModel):
    _pixels: int = PrivateAttr(default=0)
    _size: tuple[int, int] = PrivateAttr(default=(0, 0))
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    media_type: Literal["image/png", "image/jpeg", "image/gif", "image/webp"]
    data: str = Field(max_length=12_000_000)

    @field_validator("data")
    @classmethod
    def valid_base64(cls, value):
        base64.b64decode(value, validate=True)
        return value

    @model_validator(mode="after")
    def valid_image(self):
        raw = base64.b64decode(self.data)
        signatures = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff",
                      "image/gif": b"GIF8", "image/webp": b"RIFF"}
        if not raw.startswith(signatures[self.media_type]):
            raise ValueError("El adjunto no coincide con el tipo de imagen.")
        if self.media_type == "image/webp" and raw[8:12] != b"WEBP":
            raise ValueError("WebP no válido.")
        try:
            with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "GIF", "WEBP"]) as image:
                width, height = image.size
                if max(width, height) > 20_000 or width * height > 20_000_000:
                    raise ValueError("Cada imagen admite hasta 20 megapíxeles y 20.000 píxeles por lado.")
                self._pixels, self._size = width * height, (width, height)
                image.verify()
        except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
            raise ValueError("El adjunto no es una imagen íntegra y compatible.") from exc
        return self

    @property
    def reading_pixels(self) -> int:
        """Pixels once narrowed to the reader's screen, as a Cuaderno de unidad stores it."""
        width, height = self._size
        return width * height if width <= SCREEN_WIDTH else SCREEN_WIDTH * max(1, round(height * SCREEN_WIDTH / width))


WritingMode = Literal["original", "narrative", "simple", "step_by_step", "review"]
StudyAids = Literal["none", "visual", "practice", "complete"]
Language = Literal["es", "gl"]


NOTEBOOK_PIXELS = 400_000_000
# A notebook without AI is bounded by what one request carries (images, 36 MB) rather than by
# its notes; magazines and anything the AI reads keep the editorial limits.
NOTEBOOK_NOTES, NOTEBOOK_ASSETS, NOTEBOOK_CHARS = 400, 600, 3_000_000
EDITORIAL_NOTES, EDITORIAL_ASSETS, EDITORIAL_CHARS = 100, 200, 600_000
SectionKind = Literal["resumen", "autoevaluacion", "entender", "practicas", "consultar", "chuleta", "glosario", "simulacro"]


class BookSection(BaseModel):
    kind: SectionKind
    detail: str = Field(default="", max_length=120)
    source_ids: list[str] = Field(min_length=1, max_length=NOTEBOOK_NOTES)


class BookTopic(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(default="", max_length=240)
    sections: list[BookSection] = Field(min_length=1, max_length=20)


class BookPart(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    final_review: bool = False
    topics: list[BookTopic] = Field(min_length=1, max_length=100)


class Book(BaseModel):
    """Receta de libro as the plugin resolved it from the vault: every note of the request, once, in reading order."""
    code: str = Field(default="", max_length=40)
    motto: str = Field(default="", max_length=300)
    color: str = Field(default="", pattern=r"^(#[0-9a-fA-F]{6})?$")
    edition: Literal["full", "review"] = "full"
    parts: list[BookPart] = Field(min_length=1, max_length=30)

    def topics(self) -> list[BookTopic]:
        return [topic for part in self.parts for topic in part.topics]

    def source_ids(self) -> list[str]:
        return [i for topic in self.topics() for section in topic.sections for i in section.source_ids]


class PublicationRequest(BaseModel):
    title: str = Field(default="", max_length=160)
    intent: str = Field(default="", max_length=2000)
    preserve_order: bool = False
    style: Literal["editorial", "retro90", "study", "notebook"] = "study"
    artwork: Literal["none", "generated"] = "none"
    writing_mode: WritingMode = "original"
    study_aids: StudyAids = "none"
    language: Language = "es"
    use_ai: bool = False
    send_to_kobo: bool = False
    notes: list[Source] = Field(min_length=1, max_length=NOTEBOOK_NOTES)
    assets: list[Asset] = Field(default_factory=list, max_length=NOTEBOOK_ASSETS)
    book: Book | None = None
    # Kobo's own engine: margen-<id>.kepub.epub with koboSpan marks.
    kepub: bool = False
    # Cuaderno: the vault folder it comes from, and the edition this one replaces on the reader.
    folder: str = Field(default="", max_length=1000)
    replaces: str = Field(default="", pattern=r"^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})?$")

    @model_validator(mode="after")
    def unique_ids_and_size(self):
        if self.intent.strip() or self.writing_mode != "original" or self.study_aids != "none":
            self.use_ai = True
        if self.style == "editorial":
            self.style = "study"
        if self.style == "study" and self.artwork != "none":
            raise ValueError("Revista de estudio no genera ilustraciones.")
        if self.style == "notebook" and (self.artwork != "none" or self.writing_mode != "original" or self.study_aids != "none"):
            raise ValueError("El cuaderno de unidad conserva tus notas: no las reescribe, no añade apoyos ni ilustraciones.")
        for values in [self.notes, self.assets]:
            if len({v.id for v in values}) != len(values):
                raise ValueError("Identificadores repetidos.")
        if self.style != "notebook" and (len(self.notes) > EDITORIAL_NOTES or len(self.assets) > EDITORIAL_ASSETS):
            raise ValueError(f"Selecciona como máximo {EDITORIAL_NOTES} notas y {EDITORIAL_ASSETS} imágenes por revista.")
        if (self.use_ai or self.style != "notebook") and sum(len(n.markdown) for n in self.notes) > EDITORIAL_CHARS:
            raise ValueError("Selecciona menos notas: máximo 600.000 caracteres por revista o por cuaderno con IA.")
        if sum(len(n.markdown) for n in self.notes) > NOTEBOOK_CHARS:
            raise ValueError("El cuaderno supera 3.000.000 de caracteres por tomo. Prelo debería haberlo partido; vuelve a crearlo.")
        if self.replaces and self.style != "notebook":
            raise ValueError("Solo un cuaderno de estudio tiene nuevas versiones.")
        if self.book is not None:
            if self.style != "notebook":
                raise ValueError("Solo un cuaderno de estudio se organiza en partes y temas.")
            ids, notes = self.book.source_ids(), [n.id for n in self.notes]
            if len(ids) != len(set(ids)) or set(ids) != set(notes):
                raise ValueError("El libro debe incluir cada nota exactamente una vez.")
            if ids != notes:
                raise ValueError("El libro debe seguir el orden de las notas enviadas.")
        if self.style == "notebook":
            # The notebook stores every picture at the reader's width, so it counts them that way.
            if sum(a.reading_pixels for a in self.assets) > NOTEBOOK_PIXELS:
                raise ValueError("Las imágenes superan 400 megapíxeles por tomo. Prelo debería haber partido el cuaderno; vuelve a crearlo.")
        elif sum(a._pixels for a in self.assets) > 80_000_000:
            raise ValueError("Los adjuntos superan 80 megapíxeles por edición. Selecciona menos imágenes.")
        if sum(len(a.data) for a in self.assets) > 32_000_000:
            raise ValueError("Los adjuntos superan el límite de 32 MB.")
        return self


class Chapter(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    source_ids: list[str] = Field(min_length=1)


class VisualBrief(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    placement: Literal["cover", "inside"]
    source_ids: list[str] = Field(min_length=1, max_length=100)
    concept: str = Field(min_length=1, max_length=400)
    description: str = Field(min_length=1, max_length=2000)
    caption: str = Field(max_length=500)
    anchor_heading: str = Field(default="", max_length=200)


class EditedArticle(BaseModel):
    source_id: str
    # Shown title in the edition's language; the note keeps its own for provenance.
    title: str = Field(default="", max_length=200)
    markdown: str = Field(max_length=300_000)
    aids: str = Field(max_length=100_000)


class NoteBrief(BaseModel):
    source_id: str
    title: str = Field(default="", max_length=200)
    summary: str = Field(max_length=800)
    connections: list[str] = Field(default_factory=list, max_length=10)


class Outline(BaseModel):
    """First editorial stage: structure only, so it stays small for any selection."""
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(max_length=240)
    chapters: list[Chapter] = Field(min_length=1, max_length=100)
    visuals: list[VisualBrief] = Field(default_factory=list, max_length=201)
    briefs: list[NoteBrief] = Field(default_factory=list, max_length=100)


class WrittenPart(BaseModel):
    markdown: str = Field(max_length=300_000)
    aids: str = Field(max_length=100_000)


class GlossaryEntry(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=600)
    source_ids: list[str] = Field(min_length=1, max_length=20)


class BlockFrame(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    intro: str = Field(max_length=1500)
    key_points: list[str] = Field(default_factory=list, max_length=15)


class StudyFrame(BaseModel):
    """What the AI adds around a Cuaderno de unidad; the notes themselves are never rewritten."""
    presentation: str = Field(max_length=4000)
    blocks: list[BlockFrame] = Field(max_length=100)
    glossary: list[GlossaryEntry] = Field(default_factory=list, max_length=400)


class StudyTerm(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=600)


class NoteStudy(BaseModel):
    source_id: str
    key_points: list[str] = Field(max_length=8)
    terms: list[StudyTerm] = Field(max_length=12)


class StudyNotes(BaseModel):
    """AI reading of a part of the unit: what to keep from each note it received."""
    notes: list[NoteStudy] = Field(max_length=100)


class FrameBlockDraft(BaseModel):
    title: str = Field(max_length=160)
    intro: str = Field(max_length=1500)
    key_points: list[str] = Field(max_length=12)
    order: list[str] = Field(max_length=100)


class FrameDraft(BaseModel):
    """AI frame of a whole unit, written from the key points of its notes."""
    title: str = Field(max_length=160)
    subtitle: str = Field(max_length=240)
    presentation: str = Field(max_length=4000)
    blocks: list[FrameBlockDraft] = Field(max_length=100)


class EditorialPlan(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(max_length=240)
    chapters: list[Chapter] = Field(min_length=1, max_length=100)
    visuals: list[VisualBrief] = Field(default_factory=list, max_length=201)

    articles: list[EditedArticle] = Field(default_factory=list, max_length=100)
    frame: StudyFrame | None = None

    def verify_sources(self, notes: list[Source]):
        ids = [i for c in self.chapters for i in c.source_ids]
        if len(ids) != len(set(ids)) or set(ids) != {n.id for n in notes}:
            raise ValueError("La propuesta debe incluir todas las notas exactamente una vez.")
        known = {n.id for n in notes}
        if len({v.id for v in self.visuals}) != len(self.visuals):
            raise ValueError("Identificadores de ilustración repetidos.")
        if any(not set(v.source_ids).issubset(known) for v in self.visuals):
            raise ValueError("Una ilustración referencia notas que no están en la selección.")
        return self

    def verify_visuals(self, request: PublicationRequest):
        self.verify_outline(request)
        needs_articles = request.writing_mode != "original" or request.study_aids != "none"
        ids = [a.source_id for a in self.articles]
        if needs_articles:
            if len(ids) != len(set(ids)) or set(ids) != {n.id for n in request.notes}:
                raise ValueError("La redacción debe incluir todas las notas exactamente una vez.")
            for article in self.articles:
                if request.writing_mode == "original" and article.markdown:
                    raise ValueError("El modo original no permite reescribir notas.")
                if request.writing_mode != "original" and not article.markdown.strip():
                    raise ValueError("Falta el texto adaptado de una nota.")
                if request.study_aids != "none" and not article.aids.strip():
                    raise ValueError("Faltan los apoyos de estudio de una nota.")
                if request.study_aids == "none" and article.aids:
                    raise ValueError("No se solicitaron apoyos de estudio.")
            if sum(len(a.markdown) + len(a.aids) for a in self.articles) > 1_200_000:
                raise ValueError("La redacción supera el tamaño máximo de una edición.")
        elif self.articles:
            raise ValueError("No se solicitó una adaptación del contenido.")
        return self

    def verify_outline(self, request: PublicationRequest):
        self.verify_sources(request.notes)
        if request.style == "notebook":
            self.verify_blocks(request)
        elif self.frame:
            raise ValueError("Solo el cuaderno de unidad lleva presentación y glosario.")
        if request.preserve_order and [i for c in self.chapters for i in c.source_ids] != [n.id for n in request.notes]:
            raise ValueError("La propuesta no respeta el orden de tu selección. Reintenta la edición.")
        if request.style == "retro90" and request.artwork == "generated":
            if sum(v.placement == "cover" for v in self.visuals) != 1:
                raise ValueError("La revista necesita exactamente una portada temática.")
            illustrated = {v.source_ids[0] for v in self.visuals if v.placement == "inside"}
            if illustrated != {n.id for n in request.notes}:
                raise ValueError("Cada nota necesita al menos una carátula retro propia.")
        elif self.visuals:
            raise ValueError("Se propusieron ilustraciones para una edición sin generación visual.")
        return self

    def verify_blocks(self, request: PublicationRequest):
        """A notebook reads block by block: one chapter per topic of its book, or per folder block in the
        order the blocks first appear."""
        blocks = {}
        if request.book:
            for topic in request.book.topics():
                blocks[len(blocks)] = [i for section in topic.sections for i in section.source_ids]
            titles = [topic.title for topic in request.book.topics()]
        else:
            for n in request.notes:
                blocks.setdefault(n.block, []).append(n.id)
            titles = [display_block(b, request) for b in blocks]
        if [c.title for c in self.chapters] != titles:
            raise ValueError("El cuaderno debe seguir los bloques de la unidad, en su orden.")
        for chapter, ids in zip(self.chapters, blocks.values()):
            # A book keeps its sections in study order; a folder block may be reordered by the AI.
            if (chapter.source_ids if request.book else sorted(chapter.source_ids)) != (ids if request.book else sorted(ids)):
                raise ValueError(f"Cada nota debe quedarse en su bloque («{chapter.title}»).")
        if self.frame and [b.title for b in self.frame.blocks] != [c.title for c in self.chapters]:
            raise ValueError("La presentación debe acompañar a cada bloque del cuaderno.")
        known = {n.id for n in request.notes}
        if self.frame and any(not set(e.source_ids) <= known for e in self.frame.glossary):
            raise ValueError("Una entrada del glosario remite a una nota que no está en el cuaderno.")
        return self


def display_block(block: str, request: PublicationRequest) -> str:
    """Notes outside any subfolder form a block named after the unit."""
    return block or request.title.strip() or "Unidad"


class Highlight(BaseModel):
    id: str = Field(min_length=1, max_length=300)
    volume_id: str = Field(max_length=2000)
    content_id: str = Field(default="", max_length=2000)
    start_path: str = Field(default="", max_length=2000)
    text: str = Field(default="", max_length=100_000)
    annotation: str = Field(default="", max_length=100_000)
    title: str = Field(default="", max_length=1000)
    author: str = Field(default="", max_length=1000)
    created_at: str = Field(default="", max_length=100)
    color: str = Field(default="", max_length=100)


class HighlightsRequest(BaseModel):
    highlights: list[Highlight] = Field(max_length=500)
