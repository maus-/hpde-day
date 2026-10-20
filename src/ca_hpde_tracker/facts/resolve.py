import json
from typing import Any
from collections.abc import Sequence
from datetime import datetime

from .models import FactObservation, FieldCheck, ResolvedFact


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
