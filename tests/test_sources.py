import json
from pathlib import Path

import pytest

from ca_hpde_tracker.fetch import FetchDocument


def fixture(name):
    path = Path(__file__).parent / "fixtures/live"
    meta = json.loads((path / f"{name}.json").read_text())
    return FetchDocument(**meta, content=(path / f"{name}.html").read_bytes())


def test_speed_ventures_real_cards_and_coaching_conflict():
    from ca_hpde_tracker.sources.speed_ventures import SpeedVentures

    result = SpeedVentures().parse_document(fixture("sv"))
    assert len(result.candidates) == 7
    halloween = next(e for e in result.candidates if e.start_date == "2026-10-31")
    assert halloween.instruction_available is True
    assert halloween.price_usd == 340
    sunday = next(e for e in result.candidates if e.start_date == "2026-12-06")
    assert sunday.instruction_available is None
    assert "conflict" in sunday.notes.lower()


def test_msr_real_json_scoped_to_eligible_california_venues():
    from ca_hpde_tracker.sources.motorsportreg import MotorsportReg

    source = MotorsportReg()
    result = source.parse_document(fixture("msr-filtered"))
    assert result.candidates
    assert all(e.event_type in {"HPDE", "Open Track"} for e in result.candidates)
    assert all("motorsportreg.com/events/" in e.registration_url for e in result.candidates)
    assert "radius=500" in source.search_url(1)
    assert "hpde-driver-school" in source.search_url(1)


def test_msr_detail_preserves_event_boundary():
    from ca_hpde_tracker.sources.motorsportreg import MotorsportReg

    result = MotorsportReg().parse_document(fixture("hod-detail"))
    assert len(result.candidates) == 1
    e = result.candidates[0]
    assert e.start_date == "2026-11-07"
    assert e.end_date == "2026-11-08"
    assert e.sound_limit_db is None  # suggested Laguna event's 90 dB must not leak


@pytest.mark.parametrize(
    "text,start,end",
    [
        ("October 24 - 25, 2026", "2026-10-24", "2026-10-25"),
        ("Oct 31 – Nov 1, 2026", "2026-10-31", "2026-11-01"),
        ("Nov 22nd, 2026", "2026-11-22", "2026-11-22"),
        ("11/29/26", "2026-11-29", "2026-11-29"),
    ],
)
def test_date_ranges(text, start, end):
    from ca_hpde_tracker.sources.base import parse_dates

    assert parse_dates(text) == (start, end)


def test_yearless_dates_need_authoritative_context():
    from ca_hpde_tracker.sources.base import parse_dates

    with pytest.raises(ValueError):
        parse_dates("January 3")


def test_changed_markup_is_not_empty_success():
    from ca_hpde_tracker.sources.speed_ventures import SpeedVentures

    result = SpeedVentures().parse_document(
        FetchDocument(url="https://www.speedventures.com/", content=b"<h1>New site</h1>")
    )
    assert not result.complete
