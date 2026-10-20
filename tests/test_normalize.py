from datetime import date

from ca_hpde_tracker.models import Event, ReviewItem


def test_normalizes_organizer_and_requires_instruction_evidence(candidate_factory):
    from ca_hpde_tracker.normalize import normalize

    result = normalize(candidate_factory(instruction_available=True), today=date(2026, 10, 19))
    assert isinstance(result, Event)
    assert result.organizer == "Hooked On Driving"
    assert result.layout_id == "thunderhill-east"
    assert result.rules.status == "unverified"
    assert "instruction_available" not in result.model_dump()


def test_ambiguous_dates_and_event_type_go_to_review(candidate_factory):
    from ca_hpde_tracker.normalize import normalize

    for changes in [
        {"start_date": "January 3"},
        {"event_type": "Motorcycle Track Day"},
        {"venue": "Spring Mountain"},
    ]:
        assert isinstance(
            normalize(candidate_factory(**changes), today=date(2026, 10, 19)), ReviewItem
        )


def test_mixed_layout_not_silently_five_mile(candidate_factory):
    from ca_hpde_tracker.normalize import normalize

    event = normalize(candidate_factory(venue="Thunderhill 3 & 5 Mile"), today=date(2026, 10, 19))
    assert isinstance(event, Event)
    assert event.layout_id is None
    assert event.notes
