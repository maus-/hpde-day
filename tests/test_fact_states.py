from datetime import UTC, datetime

import pytest


@pytest.mark.parametrize(
    "outcome,complete,state",
    [
        ("absent", True, "not_stated"),
        ("absent", False, "not_processed"),
        ("key_missing", False, "not_processed"),
        ("source_denied", False, "unavailable"),
        ("needs_review", True, "not_processed"),
    ],
)
def test_field_states(outcome, complete, state):
    from ca_hpde_tracker.facts.models import FieldCheck
    from ca_hpde_tracker.facts.resolve import resolve_fact

    check = FieldCheck(field="price", outcome=outcome, complete=complete)
    assert resolve_fact([], check, now=datetime.now(UTC)).state == state


def test_conflict_and_stale_are_independent():
    from ca_hpde_tracker.facts.models import FactObservation, FieldCheck
    from ca_hpde_tracker.facts.resolve import resolve_fact

    a = FactObservation(field="point_by", value="required", validation="accepted")
    b = FactObservation(field="point_by", value="not_required", validation="accepted")
    result = resolve_fact(
        [a, b], FieldCheck(field="point_by", complete=True), now=datetime.now(UTC)
    )
    assert result.state == "conflicting"
    assert result.value is None
    result = resolve_fact(
        [a], FieldCheck(field="point_by", complete=False, stale=True), now=datetime.now(UTC)
    )
    assert result.state == "published" and result.stale


def test_unaccepted_proposals_never_publish():
    from ca_hpde_tracker.facts.models import FactObservation, FieldCheck
    from ca_hpde_tracker.facts.resolve import resolve_fact

    result = resolve_fact(
        [FactObservation(field="price", value=25)],
        FieldCheck(field="price", complete=True),
        now=datetime.now(UTC),
    )
    assert result.state == "not_processed"
    assert result.value is None
