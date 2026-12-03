"""Build a sample notebook EPUB from the synthetic notes in examples/notas, without the plugin or a running service.

Usage, from the checkout:  cd server && uv run python ../scripts/build_example.py --output ../data/example
Then validate it:          python3 scripts/validate_epub.py data/example/<file>.epub

Obsidian draws Mermaid diagrams before sending them; here they stay as code blocks.
"""
import argparse
import base64
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from margen.editor import plan_publication  # noqa: E402
from margen.epub import build_epub  # noqa: E402
from margen.models import PublicationRequest  # noqa: E402

UNIT = ROOT / "examples/notas/Servidores de ejemplo"
MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}


def identity(path: Path) -> str:
    return hashlib.sha1(str(path.relative_to(UNIT)).encode()).hexdigest()[:16]


def block(path: Path) -> str:
    """The first folder under the unit, as the plugin names notebook blocks."""
    parts = path.relative_to(UNIT).parts
    return re.sub(r"^\d+(?:[._-]\d+)*[ ._-]*", "", parts[0]).replace("_", " ").strip() if len(parts) > 1 else ""


def prepare(paths: list[Path]):
    notes = {path.stem: identity(path) for path in paths}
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
        note = notes.get(target.split("#")[0])
        return f"[{label or target}](margen-note:{note})" if note else label or target

    sources = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"!\[\[([^\]]+)\]\]", embed, text)
        text = re.sub(r"(?<!!)\[\[([^\]]+)\]\]", link, text)
        title = next((m[1].strip() for m in re.finditer(r"^#\s+(.+)$", text, re.M)), path.stem)
        sources.append({"id": identity(path), "path": str(path.relative_to(ROOT)), "title": title,
                        "markdown": text, "block": block(path)})
    return sources, list(assets.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = sorted(p for p in UNIT.rglob("*.md") if p.name.lower() != "index.md")
    notes, assets = prepare(paths)
    request = PublicationRequest(title="Servidores de ejemplo", style="notebook", preserve_order=True,
                                 notes=notes, assets=assets)
    plan = plan_publication(request)
    record = build_epub(request, plan, "00000000-0000-4000-8000-000000000001", args.output)
    print(args.output / record["filename"])
    for warning in record["warnings"]:
        print("aviso:", warning)


if __name__ == "__main__":
    main()
