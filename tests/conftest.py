from datetime import UTC, date, datetime

import pytest
from playwright.sync_api import sync_playwright

from ca_hpde_tracker.models import CandidateEvent, Event, Evidence


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def event_factory():
    def make(**kwargs):
        values = dict(
            title="Track day",
            organizer="Hooked On Driving",
            start_date=date(2026, 11, 7),
            end_date=date(2026, 11, 8),
            track_canonical="Thunderhill Raceway Park",
            region="NorCal",
            layout_id="thunderhill-east",
            track_config="3-Mile East",
            observed_at=datetime(2026, 10, 19, tzinfo=UTC),
        )
        values.update(kwargs)
        return Event(**values)

    return make


@pytest.fixture
def candidate_factory():
    def make(**kwargs):
        values = dict(
            source_id="test",
            title="HPDE 105dB",
            organizer="HOD - California",
            start_date="2026-11-07",
            end_date="2026-11-08",
            venue="Thunderhill East",
            event_type="HPDE",
            evidence=[
                Evidence(
                    field=f,
                    source_url="https://example.com/",
                    quote="HPDE Thunderhill East Nov 7-8, 2026",
                )
                for f in ["start_date", "venue", "event_type"]
            ],
        )
        values.update(kwargs)
        return CandidateEvent(**values)

    return make
