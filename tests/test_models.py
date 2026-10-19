from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError


def event_data(**changes):
    return dict(
        start_date=date(2026, 11, 7),
        end_date=date(2026, 11, 8),
        track_canonical="Buttonwillow Raceway Park",
        region="SoCal",
        organizer="Speed Ventures",
        title="HPDE",
        **changes,
    )


def test_unknown_is_not_false_or_open():
    from ca_hpde_tracker.models import Event

    event = Event(**event_data(registration_url="https://example.com/register"))
    assert event.novice_friendly is None
    assert event.instruction_available is None
    assert event.registration_status == "Unknown"
    assert event.day_label == "Sat–Sun"


@pytest.mark.parametrize(
    "changes",
    [
        {"end_date": "2026-11-01"},
        {"price_usd": Decimal(-1)},
        {"registration_url": "javascript:alert(1)"},
        {"region": "Nevada"},
    ],
)
def test_reject_invalid_events(changes):
    from ca_hpde_tracker.models import Event

    data = event_data()
    data.update(changes)
    with pytest.raises(ValidationError):
        Event(**data)


@pytest.mark.parametrize(
    "url",
    ["https://127.0.0.1/", "http://[::1]/", "https://user:pass@example.com/", "file:///etc/passwd"],
)
def test_public_url_validation(url):
    from ca_hpde_tracker.urls import validate_public_url

    with pytest.raises(ValueError):
        validate_public_url(url)
