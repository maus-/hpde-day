from datetime import date

import pytest


def test_default_sources_are_organizer_first():
    from ca_hpde_tracker.sources.registry import build_sources
    from ca_hpde_tracker.config import Settings

    sources = build_sources(Settings())
    ids = {s.source_id for s in sources}
    # California stays organizer-first; the open MotorsportReg listing is read only
    # for the states that have no curated organizer list.
    listing = next(s for s in sources if s.source_id == "motorsportreg")
    assert "CA" not in listing.states
    assert set(listing.states) == {"OR", "WA", "NV", "AZ"}
    assert "clubregistration" not in ids
    assert "nasa_socal" not in ids
    assert {
        "nasa",
        "track_night",
        "scca_san_diego",
        "ongrid",
        "lightspeed",
        "turn8",
        "pca_cccr",
        "pca_ggr",
        "poc",
        "golden_gate_lotus",
    } <= ids


@pytest.mark.parametrize(
    "organizer,title,notes,start",
    [
        ("Race Pace Track Days", "Chuckwalla CW", "No sessions motorcycle track day", "2026-11-07"),
        ("Xtreme Xperience", "Sonoma", "This registration is for workers only", "2026-12-17"),
        ("West Coast Racing inc.", "Beat the Heat June 22/23, 2025", "", "2028-06-27"),
        (
            "Thunderhill Raceway Park",
            "5 Mile Open Test - Lucky Dog",
            "Race-prepared cars only",
            "2026-11-13",
        ),
    ],
)
def test_pollution_cannot_publish(event_factory, organizer, title, notes, start):
    from ca_hpde_tracker.curation import exclusion_reason

    e = event_factory(
        organizer=organizer,
        title=title,
        notes=notes,
        start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(start),
    )
    assert exclusion_reason(e)


def test_scca_solo_division_can_host_car_open_track(event_factory):
    from ca_hpde_tracker.curation import exclusion_reason

    e = event_factory(
        organizer="SCCA - San Diego Region - Solo",
        title="San Diego SCCA Open Track Weekend",
        notes="Coaching and four sessions for drivers",
    )
    assert exclusion_reason(e) is None


def test_structured_official_schedule_keeps_linked_checkout():
    from ca_hpde_tracker.sources.official import OrganizerSource, OrganizerConfig
    from ca_hpde_tracker.fetch import FetchDocument

    source = OrganizerSource(
        OrganizerConfig("club", "Example Club", "https://example.com/calendar")
    )
    doc = FetchDocument(
        url=source.start_url,
        content=b"""<script type="application/ld+json">{"@type":"Event","name":"HPDE at Thunderhill East","startDate":"2026-11-07","endDate":"2026-11-08","location":{"name":"Thunderhill East"},"url":"https://example.com/event/one","offers":{"url":"https://exampleclub.motorsportreg.com/events/one"}}</script>""",
    )
    result = source.parse_document(doc)
    assert len(result.candidates) == 1
    assert (
        result.candidates[0].registration_url == "https://exampleclub.motorsportreg.com/events/one"
    )
    assert result.candidates[0].official_source_url == "https://example.com/calendar"
