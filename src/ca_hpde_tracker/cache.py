"""SQLite metadata and atomic content files; safe across concurrent readers."""

import fcntl
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextmanager
def refresh_lock(directory: Path):
    directory = directory.resolve()
    directory.parent.mkdir(parents=True, exist_ok=True)
    # A sibling survives directory cutover; acquire before creating live state.
    with (directory.parent / (directory.name + ".refresh.lock")).open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another refresh is running; retry when it finishes") from None
        try:
            directory.mkdir(parents=True, exist_ok=True)
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


class Cache:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "cache.sqlite3"
        # WAL mode changes need an exclusive initialization lock; SQLite's busy
        # timeout does not serialize simultaneous journal-mode transitions.
        with (directory / "schema.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.connect() as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS documents (url TEXT PRIMARY KEY, metadata TEXT)"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS extractions (key TEXT PRIMARY KEY, payload TEXT)"
                )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            with db:
                yield db
        finally:
            db.close()

    def get_document(self, url: str):
        from .fetch import FetchDocument

        with self.connect() as db:
            row = db.execute("SELECT metadata FROM documents WHERE url=?", (url,)).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        path = self.directory / "bodies" / data.pop("hash")
        if not path.exists():
            return None
        data["content"] = path.read_bytes()
        return FetchDocument.model_validate(data)

    def put_document(self, doc) -> None:
        digest = hashlib.sha256(doc.content).hexdigest()
        atomic_write(self.directory / "bodies" / digest, doc.content)
        data = doc.model_dump(mode="json", exclude={"content"})
        data["hash"] = digest
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO documents VALUES (?, ?)", (doc.url, json.dumps(data))
            )

    def get_extraction(self, key: str) -> str | None:
        with self.connect() as db:
            row = db.execute("SELECT payload FROM extractions WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def put_extraction(self, key: str, payload: str) -> None:
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO extractions VALUES (?, ?)", (key, payload))
