from datetime import date


def test_projection_compacts_dates_and_groups_without_merging(event_factory):
    from ca_hpde_tracker.projection import project_event
    from ca_hpde_tracker.models import DrivingGroup, RulesReport, DriverRequirement

    event = event_factory(
        rules=RulesReport(
            groups=[
                DrivingGroup(name="Green", point_by="required"),
                DrivingGroup(
                    name="Blue",
                    point_by="required",
                    requirements=[
                        DriverRequirement(kind="solo_signoff", text="Solo sign-off required")
                    ],
                ),
            ]
        )
    )
    view = project_event(event, event.facts, today=date(2026, 10, 19))
    assert view["date_label"] == "Nov 7–8"
    assert view["rules_summary"] == ["Point-by required · 2 groups"]
    assert len(view["groups"]) == 2
    assert view["groups"][0]["requirements"] == []
    assert view["groups"][1]["requirements"][0]["kind"] == "solo_signoff"
    assert view["price_display"] == "—"


def test_bad_legacy_prices_do_not_appear_in_calendar(event_factory, tmp_path):
    from ca_hpde_tracker.outputs.calendar import write_calendar
    from ca_hpde_tracker.models import utcnow
    from icalendar import Calendar

    path = tmp_path / "events.ics"
    event = event_factory(price_usd=50000)
    write_calendar([event], path, generated_at=utcnow())
    assert "$50000" not in str(
        Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]["description"]
    )
