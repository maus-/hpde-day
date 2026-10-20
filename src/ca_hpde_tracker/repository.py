import sqlite3
import fcntl
from collections.abc import Sequence
from contextlib import contextmanager
from pathlib import Path

from .models import Event, ReviewItem, RulesReport, SourceHealth, utcnow
from .reconcile import reconcile
from .rules import event_fingerprint
from .sources.base import SourceResult


class Repository:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with (path.parent / "schema.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.connect() as db:
                version = db.execute("PRAGMA user_version").fetchone()[0]
                if version > 2:
                    raise RuntimeError("Database was created by a newer tracker version")
                db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS observations (key TEXT PRIMARY KEY, source TEXT, active INTEGER, payload TEXT);
                CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT);
                CREATE TABLE IF NOT EXISTS health (source TEXT PRIMARY KEY, payload TEXT);
                CREATE TABLE IF NOT EXISTS reviews (source TEXT, payload TEXT, UNIQUE(source,payload));
                CREATE TABLE IF NOT EXISTS rule_reports (event_id TEXT PRIMARY KEY, payload TEXT);
                PRAGMA user_version=2;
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
            else:
                # Only observations not refreshed below are stale after partial discovery.
                for key, payload in db.execute(
                    "SELECT key,payload FROM observations WHERE source=? AND active=1",
                    (result.source_id,),
                ).fetchall():
                    retained = Event.model_validate_json(payload).model_copy(update={"stale": True})
                    db.execute(
                        "UPDATE observations SET payload=? WHERE key=?",
                        (retained.model_dump_json(), key),
                    )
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
                if complete and not result.stale and result.enrichment_complete
                else "partial"
                if normalized
                else "unavailable",
                last_attempt=utcnow(),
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
            current = [
                Event.model_validate_json(r[0])
                for r in db.execute("SELECT payload FROM observations WHERE active=1")
            ]
            merged = reconcile(old, current)
            ids = {e.event_id for e in merged.events}
            absorbed = {
                e.event_id
                for e in old
                if e.event_id not in ids
                and e.observation_keys
                and all(key in merged.mappings for key in e.observation_keys)
            }
            events = merged.events + [
                e.model_copy(update={"unconfirmed": True, "stale": True})
                for e in old
                if e.event_id not in ids and e.event_id not in absorbed
            ]
            for event_id in absorbed:
                db.execute("DELETE FROM events WHERE id=?", (event_id,))
                db.execute("DELETE FROM rule_reports WHERE event_id=?", (event_id,))
            for event in events:
                db.execute(
                    "INSERT OR REPLACE INTO events VALUES (?,?)",
                    (event.event_id, event.model_dump_json()),
                )

    def list_events(self) -> list[Event]:
        with self.connect() as db:
            events = [
                Event.model_validate_json(r[0]) for r in db.execute("SELECT payload FROM events")
            ]
            reports = {
                row[0]: RulesReport.model_validate_json(row[1])
                for row in db.execute("SELECT event_id,payload FROM rule_reports")
            }
        for event in events:
            report = reports.get(event.event_id)
            if report and report.event_fingerprint == event_fingerprint(event):
                event.rules = report
        return events

    def save_rules(self, event: Event, report: RulesReport) -> None:
        if report.event_fingerprint != event_fingerprint(event):
            raise ValueError("Rule report does not match current event context")
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO rule_reports VALUES (?,?)",
                (event.event_id, report.model_dump_json()),
            )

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
