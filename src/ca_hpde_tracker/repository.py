import sqlite3
from collections.abc import Sequence
from contextlib import contextmanager
from pathlib import Path

from .models import Event, ReviewItem, SourceHealth
from .reconcile import reconcile
from .sources.base import SourceResult


class Repository:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("Database was created by a newer tracker version")
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS observations (key TEXT PRIMARY KEY, source TEXT, active INTEGER, payload TEXT);
                CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT);
                CREATE TABLE IF NOT EXISTS health (source TEXT PRIMARY KEY, payload TEXT);
                CREATE TABLE IF NOT EXISTS reviews (source TEXT, payload TEXT, UNIQUE(source,payload));
                PRAGMA user_version=1;
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            with db:
                yield db
        finally:
            db.close()

    def apply_source(
        self, result: SourceResult, normalized: Sequence[Event], reviews: Sequence[ReviewItem]
    ) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT payload FROM health WHERE source=?", (result.source_id,)
            ).fetchone()
            previous = (
                SourceHealth.model_validate_json(row[0])
                if row
                else SourceHealth(source_id=result.source_id)
            )
            complete = result.complete and (bool(normalized) or result.recognized_empty)
            if complete:
                db.execute("UPDATE observations SET active=0 WHERE source=?", (result.source_id,))
            for event in normalized:
                event = event.model_copy(update={"stale": result.stale})
                for key in event.observation_keys:
                    db.execute(
                        "INSERT OR REPLACE INTO observations VALUES (?,?,1,?)",
                        (key, result.source_id, event.model_dump_json()),
                    )
            health = SourceHealth(
                source_id=result.source_id,
                state="verified"
                if complete and not result.stale
                else "partial"
                if normalized
                else "unavailable",
                last_attempt=result.observed_at,
                last_success=result.observed_at
                if complete and not result.stale
                else previous.last_success,
                count=len(normalized),
                stale=result.stale or not complete,
                warnings=result.warnings,
            )
            db.execute(
                "INSERT OR REPLACE INTO health VALUES (?,?)",
                (result.source_id, health.model_dump_json()),
            )
            if complete:
                db.execute("DELETE FROM reviews WHERE source=?", (result.source_id,))
            for review in reviews:
                db.execute(
                    "INSERT OR IGNORE INTO reviews VALUES (?,?)",
                    (result.source_id, review.model_dump_json()),
                )
            old = [
                Event.model_validate_json(r[0]) for r in db.execute("SELECT payload FROM events")
            ]
            stale_sources = {
                h.source_id
                for h in (
                    SourceHealth.model_validate_json(r[0])
                    for r in db.execute("SELECT payload FROM health")
                )
                if h.stale
            }
            current = [
                Event.model_validate_json(r[0])
                for r in db.execute("SELECT payload FROM observations WHERE active=1")
            ]
            current = [
                e.model_copy(update={"stale": e.stale or bool(set(e.source_ids) & stale_sources)})
                for e in current
            ]
            merged = reconcile(old, current)
            ids = {e.event_id for e in merged.events}
            events = merged.events + [
                e.model_copy(update={"unconfirmed": True, "stale": True})
                for e in old
                if e.event_id not in ids
            ]
            for event in events:
                db.execute(
                    "INSERT OR REPLACE INTO events VALUES (?,?)",
                    (event.event_id, event.model_dump_json()),
                )

    def list_events(self) -> list[Event]:
        with self.connect() as db:
            return [
                Event.model_validate_json(r[0]) for r in db.execute("SELECT payload FROM events")
            ]

    def list_health(self) -> list[SourceHealth]:
        with self.connect() as db:
            return [
                SourceHealth.model_validate_json(r[0])
                for r in db.execute("SELECT payload FROM health ORDER BY source")
            ]

    def list_reviews(self) -> list[ReviewItem]:
        with self.connect() as db:
            result = [
                ReviewItem.model_validate_json(r[0])
                for r in db.execute("SELECT payload FROM reviews")
            ]
        for event in self.list_events():
            result.extend(
                ReviewItem(
                    source_url=event.details_url or "",
                    reason="source_conflict",
                    explanation=note,
                    candidate={"event_id": event.event_id},
                )
                for note in event.conflicts
            )
        return result
