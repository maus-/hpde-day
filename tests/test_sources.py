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


def test_direct_sources_from_real_pages():
    from ca_hpde_tracker.sources.speed_district import SpeedDistrict
    from ca_hpde_tracker.sources.speedsf import SpeedSF
    from ca_hpde_tracker.sources.hooked_on_driving import HookedOnDriving
    from ca_hpde_tracker.sources.socal_drivers_club import SoCalDriversClub

    sd = SpeedDistrict().parse_document(fixture("sd-events"))
    assert len(sd.candidates) == 3
    assert sd.candidates[1].end_date == "2026-11-01"
    sf = SpeedSF().parse_document(fixture("sf"))
    assert any(c.start_date == "2026-11-14" and c.sound_limit_db == 105 for c in sf.candidates)
    hod = HookedOnDriving().parse_document(fixture("hod"))
    assert any(c.start_date == "2026-11-21" and c.sound_limit_db == 90 for c in hod.candidates)
    sdc = SoCalDriversClub().parse_document(fixture("sdc"))
    assert any(c.start_date == "2026-11-29" for c in sdc.candidates)
    detail = SoCalDriversClub().parse_document(fixture("sdc-detail"))
    assert len(detail.candidates) == 1
    assert detail.candidates[0].price_usd == 325
    assert detail.candidates[0].registration_status == "Open"


def test_club_login_is_not_an_event():
    from ca_hpde_tracker.sources.clubregistration import ClubRegistration

    result = ClubRegistration().parse_document(fixture("club"))
    assert not result.candidates
    assert not result.complete
    assert result.warnings


def test_club_public_event_scope():
    from ca_hpde_tracker.sources.clubregistration import ClubRegistration

    doc = FetchDocument(
        url="https://clubregistration.net/events/signUp.cfm/event/999999",
        content=b"""<h1>Drivers Clinic</h1><table><tr><td>Hosted by</td><td>Orange Coast Region PCA</td></tr><tr><td>Location</td><td>Streets of Willow</td></tr><tr><td>Event Dates</td><td>11/21/26 - 11/22/26</td></tr><tr><td>Description</td><td>HPDE with novice classroom instruction</td></tr></table>""",
    )
    result = ClubRegistration().parse_document(doc)
    assert result.candidates[0].instruction_available is True
    assert result.candidates[0].end_date == "2026-11-22"


def test_speed_district_list_offers_and_event_status():
    from ca_hpde_tracker.sources.motorsportreg import parse_detail

    result = parse_detail(fixture("sd-detail"), "speed_district", "Speed District")
    assert len(result.candidates) == 1
    e = result.candidates[0]
    assert e.price_usd == 300
    assert e.registration_status == "Open"
    assert e.event_type == "Open Track"
    assert "Big Willow" in e.venue


def test_speed_ventures_details_single_and_multiday():
    from ca_hpde_tracker.sources.speed_ventures import SpeedVentures

    single = SpeedVentures().parse_document(fixture("sv-detail")).candidates[0]
    assert single.instruction_available is True
    assert single.track_config
    multi = SpeedVentures().parse_document(fixture("sv-multi")).candidates[0]
    assert multi.start_date == "2026-10-24"
    assert multi.end_date == "2026-10-25"


def test_explicit_crossyear_range():
    from ca_hpde_tracker.sources.base import parse_dates

    assert parse_dates("December 31, 2026 - January 1, 2027") == ("2026-12-31", "2027-01-01")


def test_open_track_detail_not_rejected_as_unknown_type():
    from ca_hpde_tracker.sources.motorsportreg import parse_detail

    doc = fixture("hod-detail")
    doc.content = doc.content.replace(b"HPDE", b"Open Track")
    assert parse_detail(doc, "motorsportreg", "Test").candidates[0].event_type == "Open Track"
