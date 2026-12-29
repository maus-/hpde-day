import sqlite3
import json
from decimal import Decimal
from collections.abc import Sequence
from contextlib import contextmanager
from pathlib import Path

from .models import EMPTY_STATE, Event, ReviewItem, RulesReport, SourceHealth, utcnow
from .reconcile import reconcile
from .rules import event_fingerprint
from .storage import Database
from .facts.models import ResolvedEventFacts, ResolvedFact
from .facts.resolve import merge_event_facts
from .sources.base import SourceResult


class Repository:
    def __init__(self, path: Path):
        self.path = path
        self.database = Database(path)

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
                # Read in full with nothing coming up: a quiet calendar, not a failure.
                state=("verified" if normalized else EMPTY_STATE)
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

    def retire_source(self, source_id: str) -> None:
        """Forget a connector that no longer exists, so its last listing is not kept
        as current forever. Events it found keep their identity if a successor
        source reports the same registration."""
        with self.connect() as db:
            db.execute("UPDATE observations SET active=0 WHERE source=?", (source_id,))
            db.execute("DELETE FROM health WHERE source=?", (source_id,))
            db.execute("DELETE FROM reviews WHERE source=?", (source_id,))

    def list_events(self) -> list[Event]:
        with self.connect() as db:
            events = [
                Event.model_validate_json(r[0]) for r in db.execute("SELECT payload FROM events")
            ]
            reports = {
                row[0]: RulesReport.model_validate_json(row[1])
                for row in db.execute("SELECT event_id,payload FROM rule_reports")
            }
            facts = {
                r[0]: ResolvedEventFacts.model_validate_json(r[1])
                for r in db.execute("SELECT event_id,payload FROM resolved_facts")
            }
            records = {
                r[0]: json.loads(r[1])
                for r in db.execute("SELECT event_id,payload FROM event_records")
            }
        for event in events:
            original = (
                event.facts
                if event.facts.fields
                else ResolvedEventFacts(
                    fields={"price": ResolvedFact(reason="legacy_price_pending")}
                )
            )
            event.facts = (
                merge_event_facts(original, facts[event.event_id])
                if event.event_id in facts
                else original
            )
            if event.facts.context and event.facts.context != event_fingerprint(event):
                event.facts = ResolvedEventFacts(
                    fields={"price": ResolvedFact(reason="event_context_changed")}
                )
            price = event.facts.fields.get("price")
            event.price_usd = (
                Decimal(str(price.value.get("amount")))
                if price and price.state == "published" and isinstance(price.value, dict)
                else None
            )
            for field, attribute in [
                ("sound", "sound_limit_db"),
                ("registration", "registration_status"),
            ]:
                resolved = event.facts.fields.get(field)
                if resolved and resolved.state == "published":
                    setattr(event, attribute, resolved.value)
            report = reports.get(event.event_id)
            if report and report.event_fingerprint == event_fingerprint(event):
                event.rules = report
            from .records import apply_record

            if event.event_id in records:
                apply_record(event, records[event.event_id])
        return events

    def save_record(self, event, record):
        if record.get("event_context") != event_fingerprint(event):
            raise ValueError("Record does not match event")
        with self.connect() as db:
            row = db.execute(
                "SELECT payload FROM event_records WHERE event_id=?", (event.event_id,)
            ).fetchone()
            if row:
                old = json.loads(row[0])
                if old.get("event_context") == record["event_context"]:
                    record = dict(record)
                    preserved = False
                    for field in ["summary", "fees", "groups", "useful_details"]:
                        if not record.get(field) and old.get(field):
                            record[field] = old[field]
                            preserved = True
                    if preserved:
                        record["preserved_from_older_source"] = old.get("documents") != record.get(
                            "documents"
                        ) or old.get("preserved_from_older_source", False)
                        record["checked_at"] = min(
                            old.get("checked_at", record["checked_at"]), record["checked_at"]
                        )
            db.execute(
                "INSERT OR REPLACE INTO event_records VALUES (?,?)",
                (event.event_id, json.dumps(record)),
            )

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
