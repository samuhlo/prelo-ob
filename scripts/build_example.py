"""Build a sample study notebook EPUB from the synthetic notes in examples/notas, without Obsidian or a running service.

Usage, from the checkout:  cd server && uv run python ../scripts/build_example.py --output ../data/example
Then validate it:          python3 scripts/validate_epub.py data/example/<file>.epub
With --kepub the editions are margen-<id>.kepub.epub, as the Kobo opens them with its own engine.

The recipe (libro.md) is resolved with the plugin's own code (scripts/example_book.ts, through tsx), so the
sample covers plugin and service. Obsidian draws Mermaid diagrams before sending them; here they stay as code.
"""
import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from margen.editor import plan_publication  # noqa: E402
from margen.epub import build_epub  # noqa: E402
from margen.models import PublicationRequest  # noqa: E402

UNIT = ROOT / "examples/notas/Servidores de ejemplo"
VAULT = ROOT / "examples/notas"
MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.S)
RECIPE = re.compile(r"^```prelo-libro\n(.*?)\n```", re.S | re.M)


def vault_path(path: Path) -> str:
    return str(path.relative_to(VAULT))


def identity(path: str) -> str:
    return hashlib.sha1(path.encode()).hexdigest()[:16]


def title_of(text: str, path: Path) -> str:
    return next((m[1].strip() for m in re.finditer(r"^#\s+(.+)$", text, re.M)), path.stem)


def resolve_book(notes: list[dict]):
    """The full book and its review edition, as the plugin resolves them from the folder."""
    recipe_note = UNIT / "libro.md"
    block = RECIPE.search(recipe_note.read_text(encoding="utf-8")) if recipe_note.exists() else None
    payload = {"unit": vault_path(UNIT), "recipe": yaml.safe_load(block[1]) if block else None, "notes": notes}
    result = subprocess.run(["npx", "tsx", str(ROOT / "scripts/example_book.ts")], cwd=ROOT / "plugin", input=json.dumps(payload),
                            capture_output=True, text=True, timeout=120, check=True)
    return json.loads(result.stdout)


def prepare(paths: list[Path]):
    """What the plugin sends: images as margen-asset: and links between notes as margen-note:."""
    ids = {path.stem: identity(vault_path(path)) for path in paths}
    pictures = {p.name: p for p in UNIT.rglob("*") if p.suffix.lower() in MEDIA}
    assets = {}

    def embed(match):
        name = match[1].split("|")[0]
        picture = pictures.get(name)
        if not picture:
            return match[0]
        asset = hashlib.sha1(name.encode()).hexdigest()[:16]
        assets[asset] = {"id": asset, "media_type": MEDIA[picture.suffix.lower()],
                         "data": base64.b64encode(picture.read_bytes()).decode()}
        return f"![{picture.stem}](margen-asset:{asset})"

    def link(match):
        target, _, label = match[1].partition("|")
        note = ids.get(target.split("#")[0])
        return f"[{label or target}](margen-note:{note})" if note else label or target

    sources = {}
    for path in paths:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"!\[\[([^\]]+)\]\]", embed, text)
        text = re.sub(r"(?<!!)\[\[([^\]]+)\]\]", link, text)
        sources[vault_path(path)] = {"id": identity(vault_path(path)), "path": vault_path(path), "title": title_of(text, path), "markdown": text}
    return sources, list(assets.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--kepub", action="store_true")
    args = parser.parse_args()
    files = sorted(UNIT.rglob("*.md"))
    notes = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        match = FRONTMATTER.match(text)
        notes.append({"path": vault_path(path), "frontmatter": yaml.safe_load(match[1]) if match else {}, "title": title_of(text, path)})
    resolved = resolve_book(notes)
    for number, book in enumerate(filter(None, [resolved["book"], resolved["review"]]), 1):
        order = [p for part in book["parts"] for topic in part["topics"] for section in topic["sections"] for p in section["paths"]]
        sources, assets = prepare([VAULT / path for path in order])
        request = PublicationRequest(
            title=book["title"], style="notebook", preserve_order=True, notes=[sources[p] for p in order], assets=assets, kepub=args.kepub,
            book={"code": book["code"], "motto": book["motto"], "color": book["color"], "edition": book.get("edition") or "full", "parts": [
                {"title": part["title"], "final_review": part["finalReview"], "topics": [
                    {"title": topic["title"], "subtitle": topic["subtitle"], "sections": [
                        {"kind": s["kind"], "detail": s["detail"], "source_ids": [sources[p]["id"] for p in s["paths"]]}
                        for s in topic["sections"]]} for topic in part["topics"]]} for part in book["parts"]]})
        record = build_epub(request, plan_publication(request), f"00000000-0000-4000-8000-00000000000{number}", args.output)
        print(args.output / record["filename"])
        for warning in book["warnings"] + record["warnings"]:
            print("aviso:", warning)


if __name__ == "__main__":
    main()
