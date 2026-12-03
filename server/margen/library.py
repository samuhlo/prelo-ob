"""Shared catalogue, source identities, delivery receipts and bounded binary storage."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

LOCK = threading.RLock()
# The USB connector reports every few seconds. Storing each report rewrote the database and its
# journal about 15,000 times a day (0.8 GB of SSD writes): a changed status is stored at once,
# an unchanged one only when the stored heartbeat is this old. Fresher heartbeats live in memory.
HEARTBEAT_STORE_SECONDS = 600
HEARTBEATS = {}
# Database files whose schema this process already prepared, by path: (device, inode, schema counter).
PREPARED = {}
# Parsed manifests by path: ((mtime, size, inode), summary without note text, or None if damaged).
# Polls read the whole catalogue every few seconds; a manifest is parsed again only when it changes.
SUMMARIES = {}


def now():
    return datetime.now(timezone.utc).isoformat()


def age(stamp):
    """Seconds since an ISO timestamp; a missing or malformed one counts as infinitely old."""
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(stamp)).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def edition(value):
    if str(uuid.UUID(value)) != value:
        raise ValueError("Identificador de edición no válido.")
    return value


@contextmanager
def database(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / ".library.sqlite"
    with LOCK:
        db = sqlite3.connect(path, timeout=20)
        db.row_factory = sqlite3.Row
        # The schema and its migrations run once per database file, not on every request.
        # A replaced file (a restore, a deleted catalogue) is prepared again. Linux reuses a freed
        # inode at once, so the identity also carries SQLite's schema counter: 0 in a new file.
        def identity():
            stat = path.stat()
            return stat.st_dev, stat.st_ino, db.execute("PRAGMA schema_version").fetchone()[0]
        if PREPARED.get(str(path.resolve())) != identity():
            prepare(db)
            PREPARED[str(path.resolve())] = identity()
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()


def legacy_reader(device):
    """The hash connectors before 1.0 gave a reader, firmware included. No current connector reports it."""
    return bool(re.fullmatch(r"[a-f0-9]{20}", device or ""))


def prepare(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS editions (
            id TEXT PRIMARY KEY, pinned INTEGER NOT NULL DEFAULT 0,
            delivery TEXT NOT NULL DEFAULT 'none', queued_at TEXT,
            delivered_at TEXT, device TEXT, checksum TEXT, archived_at TEXT
        );
        CREATE TABLE IF NOT EXISTS sources (
            id TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE, hash TEXT, updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS annotations (
            key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS drafts (
            id TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS kobo_commands (
            id TEXT PRIMARY KEY, kind TEXT NOT NULL, path TEXT NOT NULL, title TEXT NOT NULL,
            sha256 TEXT, state TEXT NOT NULL, message TEXT, created_at TEXT NOT NULL, done_at TEXT
        );
    """)
    # Additive command-protocol migration: historical identities and records remain intact.
    db.execute("""CREATE TABLE IF NOT EXISTS kobo_command_targets (
        id TEXT PRIMARY KEY, device TEXT NOT NULL, claim_token TEXT
    )""")
    db.execute("""UPDATE kobo_commands SET state='failed', message=?, done_at=?
        WHERE state='pending' AND id NOT IN (SELECT id FROM kobo_command_targets)""",
        ("Orden anterior sin lector identificado. Vuelve a solicitarla tras conectar el Kobo.", now()))
    # The old hash included firmware (or a mount path). It cannot prove a serial.
    # Retain the original target and payload; require a fresh explicit request.
    legacy = [r[0] for r in db.execute("SELECT id,device FROM kobo_command_targets") if legacy_reader(r[1])]
    db.executemany("""UPDATE kobo_commands SET state='failed',message=?,done_at=?
        WHERE id=? AND state IN ('pending','executing')""",
        [("Identidad antigua del lector no verificable. Vuelve a solicitar el cambio tras conectar el Kobo.", now(), identity)
         for identity in legacy])
    db.commit()


def edition_files(identity):
    """The names an edition's book may have: an EPUB or, for Kobo's own engine, a kepub."""
    return (f"margen-{identity}.epub", f"margen-{identity}.kepub.epub")


def load_manifest(path):
    """A validated manifest, note text included. Raises ValueError when it is damaged."""
    try:
        record = json.loads(path.read_text())
        identity = edition(record["id"])
        if identity != path.parent.name or record["filename"] not in edition_files(identity):
            raise ValueError()
        datetime.fromisoformat(record["created_at"])
        for field in ("title", "subtitle"):
            if not isinstance(record[field], str):
                raise ValueError()
        if not isinstance(record["sources"], list):
            raise ValueError()
        for source in record["sources"]:
            for field in ("id", "path", "title", "sha256", "href", "text"):
                if not isinstance(source[field], str):
                    raise ValueError()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ValueError("Ficha de edición dañada.") from None
    return record


def summary(path):
    """The manifest without note text, parsed again only when the file changes."""
    try:
        stat = path.stat()
    except OSError:
        return None
    signature = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
    cached = SUMMARIES.get(path)
    if cached and cached[0] == signature:
        return cached[1]
    try:
        record = load_manifest(path)
        record["sources"] = [{k: v for k, v in s.items() if k != "text"} for s in record["sources"]]
    except ValueError:
        record = None
    SUMMARIES[path] = (signature, record)
    return record


def records(root, issues=None):
    """Editions with their library state. Source text stays out: `Catalogue` reads it when needed."""
    root = Path(root)
    found = []
    for path in root.glob("*/manifest.json"):
        if path.parent.name.startswith("."):
            continue
        record = summary(path)
        if record is None:
            if issues is not None:
                issues.append({"edition": path.parent.name, "kind": "invalid_manifest"})
            continue
        found.append(record)
    with database(root) as db:
        states = {r["id"]: dict(r) for r in db.execute("SELECT * FROM editions")}
        for record in found:
            if record["id"] in states:
                continue
            # Adopt an edition the catalogue does not know yet, with its source identities.
            db.execute("INSERT OR IGNORE INTO editions(id) VALUES (?)", (record["id"],))
            for source in record["sources"]:
                db.execute("INSERT OR IGNORE INTO sources VALUES (?,?,?,?)",
                           (source["id"], source["path"], source["sha256"], record["created_at"]))
            states[record["id"]] = dict(db.execute("SELECT * FROM editions WHERE id=?", (record["id"],)).fetchone())
    result = []
    for record in found:
        book = root / record["id"] / record["filename"]
        size = book.stat().st_size if book.is_file() else None
        result.append({**record, **states[record["id"]], "available": size is not None, "bytes": size or 0})
    return sorted(result, key=lambda r: r["created_at"], reverse=True)


class Catalogue:
    """Editions by id for resolving highlights. An edition's note text is read only when asked for."""

    def __init__(self, root):
        self.root = Path(root)
        self.editions = {r["id"]: r for r in records(root)}
        self.complete = {}

    def get(self, identity, default=None):
        if identity not in self.editions:
            return default
        if identity not in self.complete:
            try:
                sources = load_manifest(self.root / identity / "manifest.json")["sources"]
            except ValueError:
                return default
            self.complete[identity] = {**self.editions[identity], "sources": sources}
        return self.complete[identity]


def source_ids(root, items):
    records(root)  # Adopt identities of editions created before the shared catalogue.
    with database(root) as db:
        result, used = [], set()
        for item in items:
            path = item["path"].replace("\\", "/")
            if path.startswith("/") or any(p in {"", ".", ".."} for p in path.split("/")):
                raise ValueError("La nota debe tener una ruta relativa dentro del vault.")
            requested = item.get("id")
            if requested:
                edition(requested)
            by_path = db.execute("SELECT * FROM sources WHERE path=?", (path,)).fetchone()
            by_id = db.execute("SELECT * FROM sources WHERE id=?", (requested,)).fetchone() if requested else None
            if by_path and by_id and by_path["id"] != by_id["id"]:
                raise ValueError("La identidad de esta nota entra en conflicto con otra ruta. Revisa sus propiedades.")
            identity = by_id["id"] if by_id else by_path["id"] if by_path else requested or str(uuid.uuid4())
            if identity in used:
                raise ValueError("Dos notas seleccionadas tienen el mismo margen_id. Conserva un identificador distinto para cada nota.")
            used.add(identity)
            db.execute("INSERT INTO sources VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET path=excluded.path, hash=excluded.hash, updated_at=excluded.updated_at",
                       (identity, path, item["sha256"], now()))
            result.append({"id": identity, "path": path})
        return result


def event(db, kind, data):
    db.execute("INSERT INTO events(at,kind,data) VALUES (?,?,?)", (now(), kind, json.dumps(data, ensure_ascii=False)))


def change(root, identity, action):
    edition(identity)
    current = next((r for r in records(root) if r["id"] == identity), None)
    if current is None:
        raise ValueError("Edición no encontrada.")
    with database(root) as db:
        if action in {"queue", "pin"} and not current["available"]:
            raise ValueError("El archivo de esta edición se retiró para liberar espacio.")
        if current["delivery"] == "transferring" and action in {"queue", "cancel", "delete"}:
            started = datetime.fromisoformat(current["queued_at"])
            if (datetime.now(timezone.utc) - started).total_seconds() < 300:
                raise ValueError("Esta edición se está copiando. Espera a que termine o a que caduque el intento.")
        if action in {"cancel", "delete"} and current.get("replacement_command"):
            # The old version leaves the reader only together with this one.
            db.execute("UPDATE kobo_commands SET state='cancelled',done_at=? WHERE id=? AND state='pending'",
                       (now(), current["replacement_command"]))
        if action == "queue":
            db.execute("UPDATE editions SET delivery='queued',queued_at=? WHERE id=?", (now(), identity))
        elif action == "cancel":
            db.execute("UPDATE editions SET delivery='none' WHERE id=?", (identity,))
        elif action == "delete":
            # Retain provenance so annotations from a Kobo copy still resolve.
            folder = Path(root) / identity
            for name in (*edition_files(identity), "cover.svg"):
                (folder / name).unlink(missing_ok=True)
            db.execute("UPDATE editions SET delivery='none',queued_at=NULL,pinned=0,archived_at=COALESCE(archived_at,?) WHERE id=?",
                       (now(), identity))
        elif action in {"pin", "unpin"}:
            db.execute("UPDATE editions SET pinned=? WHERE id=?", (action == "pin", identity))
        else:
            raise ValueError("Acción no válida.")
        event(db, action, {"edition": identity})
    return next(r for r in records(root) if r["id"] == identity)


def receipt(root, identity, checksum, device):
    edition(identity)
    book = next((Path(root) / identity / name for name in edition_files(identity) if (Path(root) / identity / name).is_file()),
                Path(root) / identity / edition_files(identity)[0])
    if not book.is_file() or hashlib.sha256(book.read_bytes()).hexdigest() != checksum:
        raise ValueError("La copia recibida no coincide con la edición del servidor.")
    with database(root) as db:
        db.execute("UPDATE editions SET delivery='sent',delivered_at=?,device=?,checksum=? WHERE id=?",
                   (now(), device, checksum, identity))
        event(db, "delivered", {"edition": identity, "device": device})


def claim(root, identity, device):
    edition(identity)
    with database(root) as db:
        row = db.execute("SELECT * FROM editions WHERE id=?", (identity,)).fetchone()
        if row is None or row["delivery"] not in {"queued", "transferring"}:
            raise ValueError("Esta edición ya no está pendiente.")
        if row["delivery"] == "transferring" and row["device"] != device:
            if (datetime.now(timezone.utc) - datetime.fromisoformat(row["queued_at"])).total_seconds() < 300:
                raise ValueError("Otro lector está recibiendo esta edición.")
        db.execute("UPDATE editions SET delivery='transferring',queued_at=?,device=? WHERE id=?", (now(), device, identity))


def binary_files(root):
    """Library binaries. They all sit one folder down (editions, staging, uploads, art cache),
    so the scan stops there instead of walking the whole volume on every library read."""
    for folder in os.scandir(root):
        if not folder.is_dir(follow_symlinks=False):
            continue
        for entry in os.scandir(folder.path):
            if entry.is_file(follow_symlinks=False) and (
                    folder.name == ".art-cache" or os.path.splitext(entry.name)[1] in {".epub", ".svg", ".jpg", ".png"}):
                yield Path(entry.path)


def storage(root):
    with database(root) as db:
        row = db.execute("SELECT value FROM settings WHERE key='limit_bytes'").fetchone()
        limit = int(row[0]) if row else 10_000_000_000
    used = sum(p.stat().st_size for p in binary_files(root))
    cache = sum(p.stat().st_size for p in (Path(root) / ".art-cache").glob("*") if p.is_file())
    return {"used_bytes": used, "limit_bytes": limit, "cache_bytes": cache,
            "free_disk_bytes": shutil.disk_usage(root).free}


def cleanup(root, incoming=0, protected=(), force=False, limit_bytes=None):
    """Retire binaries only; provenance survives indefinitely. Caller holds LOCK."""
    with LOCK:
        state = storage(root)
        if limit_bytes is not None:
            state["limit_bytes"] = limit_bytes
        if incoming > state["limit_bytes"]:
            raise ValueError("Esta edición supera por sí sola el límite de biblioteca.")
        if state["used_bytes"] + incoming <= state["limit_bytes"] and not force:
            return {"removed": [], **state}
        target = min(int(state["limit_bytes"] * .9), state["limit_bytes"] - incoming)
        candidates = [r for r in reversed(records(root)) if r["id"] not in protected and not r["pinned"]
                      and r["delivery"] not in {"queued", "transferring"} and r["available"]]
        reclaimable = sum(p.stat().st_size for r in candidates for name in (r["filename"], "cover.svg")
                          if (p := Path(root) / r["id"] / name).is_file())
        cache_bytes = sum(p.stat().st_size for p in (Path(root) / ".art-cache").glob("*") if p.is_file())
        if state["used_bytes"] + incoming - cache_bytes - reclaimable > state["limit_bytes"]:
            raise ValueError("No hay espacio sin retirar ediciones protegidas o pendientes. Amplía el límite o libera alguna.")
        for cache in (Path(root) / ".art-cache", Path(root) / ".ai-cache"):
            if cache.is_dir():
                for p in cache.iterdir():
                    if p.is_file():
                        p.unlink()
        removed = []
        used = storage(root)["used_bytes"]
        for record in candidates:
            if used <= target:
                break
            folder = Path(root) / record["id"]
            # Never remove manifest.json: it is required to resolve future highlights.
            for name in (record["filename"], "cover.svg"):
                file = folder / name
                if file.is_file():
                    used -= file.stat().st_size
                    file.unlink()
            with database(root) as db:
                db.execute("UPDATE editions SET archived_at=? WHERE id=?", (now(), record["id"]))
            removed.append(record["id"])
        if removed:
            with database(root) as db:
                event(db, "retention", {"editions": removed})
        final = storage(root)
        final["limit_bytes"] = state["limit_bytes"]
        if final["used_bytes"] + incoming > final["limit_bytes"]:
            raise ValueError("No hay espacio sin retirar ediciones protegidas o pendientes. Amplía el límite o libera alguna.")
        return {"removed": removed, **final}


def set_limit(root, gigabytes):
    if not 1 <= gigabytes <= 1000:
        raise ValueError("El límite debe estar entre 1 y 1000 GB.")
    with LOCK:
        result = cleanup(root, limit_bytes=int(gigabytes * 1_000_000_000))
        with database(root) as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES ('limit_bytes',?)", (str(int(gigabytes * 1_000_000_000)),))
            event(db, "limit", {"gb": gigabytes})
        return result


def device_state(root, payload=None):
    key = str(Path(root).resolve())
    with database(root) as db:
        row = db.execute("SELECT value FROM settings WHERE key='device'").fetchone()
        state = json.loads(row[0]) if row else None
        if payload is not None:
            HEARTBEATS[key] = now()
            known = state is not None and {k: v for k, v in state.items() if k != "heartbeat_at"} == payload
            if not known or age(state.get("heartbeat_at")) >= HEARTBEAT_STORE_SECONDS:
                state = {**payload, "heartbeat_at": HEARTBEATS[key]}
                db.execute("INSERT OR REPLACE INTO settings VALUES ('device',?)", (json.dumps(state, ensure_ascii=False),))
        if state is None:
            state = {"state": "offline", "message": "Conector USB pendiente."}
        elif HEARTBEATS.get(key, "") > state.get("heartbeat_at", ""):
            state["heartbeat_at"] = HEARTBEATS[key]
        command = db.execute("SELECT value FROM settings WHERE key='sync_request'").fetchone()
        state["request"] = command[0] if command else ""
        return state


def save_inventory(root, payload):
    with database(root) as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES ('inventory',?)",
                   (json.dumps({**payload, "at": now()}, ensure_ascii=False),))


def inventory(root):
    with database(root) as db:
        row = db.execute("SELECT value FROM settings WHERE key='inventory'").fetchone()
    return json.loads(row[0]) if row else None


def on_kobo(record, books, seen):
    """Where a delivered edition really is, judged from the last inventory of the reader."""
    if seen is None or record["delivery"] != "sent":
        return None
    if record["delivered_at"] and record["delivered_at"] > seen["at"]:
        return "copied"
    if record["id"] in books:
        return "imported" if books[record["id"]].get("present", False) else "missing"
    return "not_imported" if record["id"] in seen.get("unimported", []) else "missing"


def request_sync(root):
    with database(root) as db:
        value = str(uuid.uuid4())
        db.execute("INSERT OR REPLACE INTO settings VALUES ('sync_request',?)", (value,))
        return {"request": value}


def dashboard(root):
    issues = []
    catalogue = records(root, issues)
    with database(root) as db:
        events = [dict(r) for r in db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 30")]
    seen = inventory(root)
    books = {b["edition"]: b for b in (seen or {}).get("books", []) if b.get("edition")}
    return {"publications": [{**{k: r.get(k) for k in
            ("id", "title", "subtitle", "created_at", "style", "writing_mode", "study_aids", "filename", "available", "bytes", "pinned", "delivery", "delivered_at", "archived_at",
             "folder", "replaces")},
            "edition": (r.get("book") or {}).get("edition"),
            "on_kobo": on_kobo(r, books, seen), "percent_read": books.get(r["id"], {}).get("percent")}
            for r in catalogue], "storage": storage(root), "device": device_state(root), "issues": issues,
            "kobo": {"at": seen["at"], "books": seen["books"]} if seen else None,
            "events": [{**r, "data": json.loads(r["data"])} for r in events]}


def save_annotations(root, highlights):
    with database(root) as db:
        for value in highlights:
            key = hashlib.sha256((value["volume_id"] + "\0" + value["id"]).encode()).hexdigest()
            db.execute("INSERT OR REPLACE INTO annotations VALUES (?,?,?)",
                       (key, json.dumps(value, ensure_ascii=False), now()))


def backup(root):
    """Consistent logical catalogue plus pinned binaries; excludes generated cache."""
    import tempfile
    import os
    import zipfile
    with LOCK:
        issues = []
        catalogue = records(root, issues)
        if issues:
            raise ValueError("Hay fichas dañadas. Repara o recupera esas ediciones antes de sustituir el backup anterior.")
        with database(root) as db:
            uploads = [dict(r) for r in db.execute("SELECT id,sha256 FROM kobo_commands WHERE kind='upload' AND state IN ('pending','executing','failed')")]
        upload_files = []
        for item in uploads:
            file = Path(root) / ".uploads" / (edition(item["id"]) + ".epub")
            if file.is_file():
                with file.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                        raise ValueError("Una subida no supera la comprobación del backup.")
                upload_files.append(file)
        required = (Path(root) / ".library.sqlite").stat().st_size * 2 + 128_000_000 + sum(p.stat().st_size for p in upload_files)
        for record in catalogue:
            required += (Path(root) / record["id"] / "manifest.json").stat().st_size
            if record["pinned"] or record["delivery"] in {"queued", "transferring"}:
                required += record["bytes"]
        if shutil.disk_usage(tempfile.gettempdir()).free < required:
            raise ValueError("Falta espacio temporal para exportar la biblioteca protegida.")
        fd, name = tempfile.mkstemp(prefix="margen-backup-", suffix=".zip")
        os.close(fd)
        path = Path(name)
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                with database(root) as db, archive.open("catalogue.sql", "w", force_zip64=True) as output:
                    for line in db.iterdump():
                        output.write((line + "\n").encode())
                for file in upload_files:
                    archive.write(file, ".uploads/" + file.name)
                for record in catalogue:
                    folder = Path(root) / record["id"]
                    archive.write(folder / "manifest.json", record["id"] + "/manifest.json")
                    if record["pinned"] or record["delivery"] in {"queued", "transferring"}:
                        for name in (record["filename"], "cover.svg"):
                            if (folder / name).is_file():
                                archive.write(folder / name, record["id"] + "/" + name)
            return path
        except BaseException:
            path.unlink(missing_ok=True)
            raise


def drafts(root, identity=None, payload=None):
    with database(root) as db:
        if identity:
            edition(identity)
            if payload is None:
                db.execute("DELETE FROM drafts WHERE id=?", (identity,))
            else:
                db.execute("INSERT OR REPLACE INTO drafts VALUES (?,?,?)",
                           (identity, json.dumps(payload, ensure_ascii=False), now()))
        return [{"id": r["id"], **json.loads(r["value"]), "updated_at": r["updated_at"]}
                for r in db.execute("SELECT * FROM drafts ORDER BY updated_at DESC")]
