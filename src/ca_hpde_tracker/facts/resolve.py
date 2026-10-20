import json
from typing import Any
from collections.abc import Sequence
from datetime import datetime

from .models import FactObservation, FieldCheck, ResolvedFact, ResolvedEventFacts


def resolve_fact(
    observations: Sequence[FactObservation], check: FieldCheck, *, now: datetime
) -> ResolvedFact:
    accepted = [o for o in observations if o.validation == "accepted" and o.value is not None]
    common: dict[str, Any] = dict(checked_at=check.checked_at, stale=check.stale)
    if accepted:
        values = {json.dumps(o.value, sort_keys=True, default=str) for o in accepted}
        evidence = [e for o in accepted for e in o.evidence]
        if len(values) > 1:
            return ResolvedFact(
                state="conflicting",
                reason="source_conflict",
                provenance=evidence,
                competing=[o.observation_id for o in accepted],
                **common,
            )
        return ResolvedFact(
            state="published",
            value=accepted[0].value,
            reason="source_supported",
            provenance=evidence,
            **common,
        )
    if any(o.validation in {"pending", "review"} for o in observations):
        return ResolvedFact(reason="needs_review", **common)
    if check.outcome in {"source_denied", "source_unavailable", "unsupported_document"}:
        return ResolvedFact(state="unavailable", reason=check.outcome, **common)
    if check.complete and check.outcome == "absent":
        return ResolvedFact(state="not_stated", reason="checked_absent", **common)
    return ResolvedFact(reason=check.outcome, **common)


def merge_event_facts(
    existing: ResolvedEventFacts, incoming: ResolvedEventFacts
) -> ResolvedEventFacts:
    merged = incoming.model_copy(deep=True)
    for field, old in existing.fields.items():
        new = merged.fields.get(field)
        outside_check = bool(old.provenance) and any(
            e.url not in incoming.documents for e in old.provenance
        )
        if old.state == "published" and outside_check and (new is None or new.state != "published"):
            merged.fields[field] = old
        elif (
            old.state == "published"
            and new
            and new.state == "published"
            and old.value != new.value
            and outside_check
        ):
            old_is_listing = all(e.source_role == "listing" for e in old.provenance)
            new_is_event = bool(new.provenance) and all(
                e.source_role == "event" for e in new.provenance
            )
            if not (old_is_listing and new_is_event):
                merged.fields[field] = ResolvedFact(
                    state="conflicting",
                    reason="source_conflict",
                    provenance=old.provenance + new.provenance,
                )
        elif new is None:
            merged.fields[field] = old
    return merged


def invalidate_document_facts(event, cache):
    for field, fact in list(event.facts.fields.items()):
        for evidence in fact.provenance:
            if not evidence.content_hash:
                continue
            document = cache.get_document(evidence.url)
            if document is not None and document.digest != evidence.content_hash:
                event.facts.fields[field] = ResolvedFact(reason="source_changed")
                if field == "price":
                    event.price_usd = None
                break
