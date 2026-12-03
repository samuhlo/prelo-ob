"""Explicit publication manifest. Adding a public file requires reviewing this list."""
from pathlib import Path

PUBLIC_FILES = set("""
.env.example
.github/RELEASE_NOTES.md
.github/workflows/ci.yml
.github/workflows/release.yml
.gitignore
AGENTS.md
CHANGELOG.md
Instalar Prelo.command
LICENSE
README.md
THIRD_PARTY_NOTICES.md
assets/LICENSE.anaco
assets/prelo-logo-firma.svg
assets/prelo-logo.svg
compose.yaml
examples/notas/Servidores de ejemplo/01_Teoria/UD01/01 Qué es un servidor.md
examples/notas/Servidores de ejemplo/01_Teoria/UD02/02 Discos y copias.md
examples/notas/Servidores de ejemplo/02_Ejercicios/examenes/99_Simulacro/Simulacro final.md
examples/notas/Servidores de ejemplo/02_Ejercicios/examenes/UD01/01 Cuestionario servidores.md
examples/notas/Servidores de ejemplo/03_Practicas/Copias/Practica copias.md
examples/notas/Servidores de ejemplo/04_Resumenes/chuleta_final.md
examples/notas/Servidores de ejemplo/04_Resumenes/explicado_facil/facil_02_copias.md
examples/notas/Servidores de ejemplo/04_Resumenes/glosario_terminos.md
examples/notas/Servidores de ejemplo/04_Resumenes/tema_01_servidores.md
examples/notas/Servidores de ejemplo/04_Resumenes/tema_02_discos.md
examples/notas/Servidores de ejemplo/adjuntos/esquema-servidor.png
examples/notas/Servidores de ejemplo/index.md
examples/notas/Servidores de ejemplo/libro.md
docs/desarrollo.md
docs/cuadernos.md
docs/work/2026-12-03-cuadernos-receta.md
docs/imagenes/apertura-90s.jpg
docs/imagenes/biblioteca.png
docs/imagenes/estilo.png
docs/imagenes/kobo.png
docs/imagenes/portada-90s.jpg
docs/imagenes/preparar.png
docs/imagenes/subrayados.png
docs/beta-acceptance.json
docs/instalacion.md
docs/privacidad.md
docs/producto.md
docs/revista-90s.md
docs/validacion-publica.md
manifest.json
plugin/build.mjs
plugin/manifest.json
plugin/package-lock.json
plugin/package.json
plugin/src/assets.d.ts
plugin/src/brand.ts
plugin/src/core.ts
plugin/src/delivery.ts
plugin/src/diagrams.ts
plugin/src/notebook.ts
plugin/src/recipe.ts
plugin/src/editorial.ts
plugin/src/installation.ts
plugin/src/connection.ts
plugin/src/main.ts
plugin/src/reader.ts
plugin/src/selection.ts
plugin/src/session.ts
plugin/src/sqlite.ts
plugin/src/studio.ts
plugin/src/updates.ts
plugin/styles.css
plugin/tests/core.test.ts
plugin/tests/delivery.test.ts
plugin/tests/diagrams.test.ts
plugin/tests/notebook.test.ts
plugin/tests/recipe.test.ts
plugin/tests/distribution.test.mjs
plugin/tests/draft-recovery.test.ts
plugin/tests/editorial.test.ts
plugin/tests/reader.test.ts
plugin/tests/selection.test.ts
plugin/tests/session.test.ts
plugin/tests/updates.test.ts
plugin/tests/installation.test.ts
plugin/tests/activation.test.ts
plugin/tests/highlight-recovery.test.ts
plugin/tests/connection.test.ts
plugin/tests/api-recovery.test.ts
plugin/tests/validation.test.ts
plugin/tsconfig.json
scripts/audit_public.py
scripts/build_release.py
scripts/build_example.py
scripts/example_book.ts
scripts/check_caption_layout.py
scripts/install.py
scripts/install_transaction.py
scripts/install_bridge.py
scripts/install_common.py
scripts/install_plugin.py
scripts/install_usb.py
scripts/public_files.py
scripts/publish_local.py
scripts/render_cover.mjs
scripts/restore_backup.py
scripts/run_bridge.py
scripts/set_version.py
scripts/setup.py
scripts/check_beta.py
scripts/fetch_epubcheck.py
scripts/smoke_service.py
scripts/validate_epub.py
server/.dockerignore
server/Dockerfile
server/margen/__init__.py
server/margen/app.py
server/margen/artwork.py
server/margen/bridge.py
server/margen/codex_editor.py
server/margen/design.py
server/margen/editor.py
server/margen/epub.py
server/margen/highlights.py
server/margen/jobs.py
server/margen/kepub.py
server/margen/kobo.py
server/margen/library.py
server/margen/models.py
server/margen/native.py
server/margen/prompts.py
server/margen/service_update.py
server/margen/updater.py
server/pyproject.toml
server/requirements.lock
server/tests/test_catalogue_load.py
server/tests/test_command_safety.py
server/tests/test_device_heartbeat.py
server/tests/test_reader_identity.py
server/tests/test_editorial_integrity.py
server/tests/test_editorial_boundaries.py
server/tests/test_editorial_modes.py
server/tests/test_import_integrity.py
server/tests/test_import_boundaries.py
server/tests/test_job_control.py
server/tests/test_slot_cancellation.py
server/tests/test_library_usb.py
server/tests/test_pipeline.py
server/tests/test_image_boundaries.py
server/tests/test_staged_editor.py
server/tests/test_storage_recovery.py
server/tests/test_study_render.py
server/tests/test_notebook.py
server/tests/test_book.py
server/tests/test_kepub.py
server/tests/test_versions.py
server/tests/test_external_epub.py
server/tests/test_service_update.py
server/uv.lock
tests/test_installation.py
tests/test_install_recovery.py
tests/test_public_boundary.py
tests/test_versions.py
tests/test_beta_gate.py
versions.json
""".strip().splitlines())


def public_files(root):
    root = Path(root).resolve()
    result = []
    for name in sorted(PUBLIC_FILES):
        path = root / name
        parts = Path(name).parts
        if any(root.joinpath(*parts[:i]).is_symlink() for i in range(1, len(parts) + 1)):
            raise ValueError("A public source cannot be a symlink: " + name)
        if path.is_file():
            if not path.resolve().is_relative_to(root):
                raise ValueError("A public source escapes its root: " + name)
            result.append(path)
    return result
