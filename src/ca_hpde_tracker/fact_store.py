import hashlib
from datetime import datetime

from .facts.models import FactObservation, FieldCheck, ResolvedEventFacts
from .facts.resolve import resolve_fact
from .storage import Database


class FactStore:
    def __init__(self, database: Database):
        self.database = database

    def put_observations(self, observations, *, connection=None):
        if connection is None:
            with self.database.transaction() as db:
                self.put_observations(observations, connection=db)
            return
        for o in observations:
            connection.execute(
                "INSERT OR REPLACE INTO fact_observations VALUES (?,?,?)",
                (o.observation_id, o.scope.event_id, o.model_dump_json()),
            )

    def put_checks(self, checks, *, connection=None):
        if connection is None:
            with self.database.transaction() as db:
                self.put_checks(checks, connection=db)
            return
        for c in checks:
            key = hashlib.sha256(
                f"{c.field}|{c.scope.model_dump_json()}|{c.document_set}".encode()
            ).hexdigest()
            connection.execute(
                "INSERT OR REPLACE INTO field_checks VALUES (?,?,?)",
                (key, c.scope.event_id, c.model_dump_json()),
            )

    def resolve_event(self, event_id: str, *, now: datetime) -> ResolvedEventFacts:
        with self.database.connection() as db:
            observations = [
                FactObservation.model_validate_json(r[0])
                for r in db.execute(
                    "SELECT payload FROM fact_observations WHERE event_id=?", (event_id,)
                )
            ]
            checks = [
                FieldCheck.model_validate_json(r[0])
                for r in db.execute(
                    "SELECT payload FROM field_checks WHERE event_id=?", (event_id,)
                )
            ]
        result = ResolvedEventFacts()
        for check in sorted(checks, key=lambda c: str(c.checked_at)):
            result.fields[check.field] = resolve_fact(
                [o for o in observations if o.field == check.field and o.scope == check.scope],
                check,
                now=now,
            )
        return result

    def save(self, event_id, facts, *, connection=None):
        if connection is None:
            with self.database.transaction() as db:
                self.save(event_id, facts, connection=db)
            return
        connection.execute(
            "INSERT OR REPLACE INTO resolved_facts VALUES (?,?)",
            (event_id, facts.model_dump_json()),
        )
