from datetime import date


def test_default_and_point_by_filter(event_factory):
    from ca_hpde_tracker.filters import FilterSpec, select_events
    from ca_hpde_tracker.models import RulesReport, DrivingGroup

    events = [
        event_factory(
            rules=RulesReport(status="verified", groups=[DrivingGroup(name="Group", point_by=x)])
        )
        for x in ["required", "not_required", "unknown"]
    ]
    assert len(select_events(events, FilterSpec(), today=date(2026, 10, 19))) == 3
    assert (
        len(select_events(events, FilterSpec(point_by="required"), today=date(2026, 10, 19))) == 1
    )
    legacy = event_factory(novice_friendly=True, instruction_available=True)
    assert not select_events([legacy], FilterSpec(point_by="required"), today=date(2026, 10, 19))


def test_sound_and_mixed_weekend(event_factory):
    from ca_hpde_tracker.filters import FilterSpec, select_events

    events = [
        event_factory(sound_limit_db=db, start_date=date(2026, 11, 6))
        for db in [90, 92, 103, 105, None]
    ]
    assert (
        len(select_events(events, FilterSpec(hide_strict_sound=True), today=date(2026, 11, 7))) == 3
    )
    for day in ["weekend", "weekday"]:
        assert len(select_events(events, FilterSpec(days=day), today=date(2026, 11, 7))) == 5
    assert not select_events(events, FilterSpec(), today=date(2026, 11, 9))


def test_track_region_search_and_cancellation(event_factory):
    from ca_hpde_tracker.filters import FilterSpec, select_events

    e = event_factory(cancelled=True)
    assert select_events([e], FilterSpec(), today=date(2026, 10, 19)) == []
    assert (
        len(
            select_events(
                [e],
                FilterSpec(tracks=["thunderhill-east"], search="HOOKED"),
                today=date(2026, 10, 19),
                include_cancelled=True,
            )
        )
        == 1
    )
    assert not select_events(
        [e], FilterSpec(region="socal"), today=date(2026, 10, 19), include_cancelled=True
    )


def test_organizer_multiselect_uses_exact_canonical_names(event_factory):
    from ca_hpde_tracker.filters import FilterSpec, select_events

    events = [
        event_factory(organizer=name)
        for name in [
            "Speed SF",
            "SDC",
            "Speed Ventures",
            "Speed District",
            "PCA - Orange Coast",
            "Porsche Owners Club",
            "Speed",
        ]
    ]
    selected = select_events(
        events, FilterSpec(organizers=["SpeedSF", "SoCal Drivers Club"]), today=date(2026, 10, 19)
    )
    assert {e.organizer for e in selected} == {"Speed SF", "SDC"}
    clubs = select_events(
        events,
        FilterSpec(organizers=["PCA - Orange Coast", "POC"], porsche_only=True),
        today=date(2026, 10, 19),
    )
    assert clubs == []  # Organizer selection intersects, rather than overrides, other filters.
