from datetime import date


def test_legacy_beginner_fields_do_not_become_rules(event_factory):
    from ca_hpde_tracker.models import Event

    old = event_factory().model_dump()
    old.update(novice_friendly=True, instruction_available=True, novice_details="Beginner safe")
    event = Event.model_validate(old)
    assert event.rules.groups == []
    assert event.rules.status == "unverified"
    assert "novice_friendly" not in event.model_dump()
    assert "instruction_available" not in event.model_dump()


def test_filters_require_one_group_to_satisfy_all_rules(event_factory):
    from ca_hpde_tracker.models import RulesReport, DrivingGroup, DriverRequirement
    from ca_hpde_tracker.filters import FilterSpec, select_events, matching_groups

    event = event_factory(
        rules=RulesReport(
            status="verified",
            groups=[
                DrivingGroup(
                    name="Green",
                    point_by="required",
                    passing_zones="straights",
                    requirements=[
                        DriverRequirement(
                            kind="prior_experience", text="Prior track experience required"
                        )
                    ],
                ),
                DrivingGroup(
                    name="Blue",
                    point_by="not_required",
                    passing_zones="anywhere",
                    requirements=[
                        DriverRequirement(
                            kind="no_prior_experience", text="No prior experience required"
                        )
                    ],
                ),
            ],
        )
    )
    f = FilterSpec(point_by="required", requirement="no_prior_experience")
    assert select_events([event], f, today=date(2026, 10, 19)) == []
    f = FilterSpec(point_by="required", passing_zones="straights", requirement="prior_experience")
    assert select_events([event], f, today=date(2026, 10, 19)) == [event]
    assert [g.name for g in matching_groups(event, f)] == ["Green"]


def test_unknown_is_not_permission_to_pass(event_factory):
    from ca_hpde_tracker.filters import FilterSpec, select_events

    event = event_factory()
    assert select_events([event], FilterSpec(), today=date(2026, 10, 19)) == [event]
    assert not select_events([event], FilterSpec(point_by="not_required"), today=date(2026, 10, 19))
    assert select_events([event], FilterSpec(point_by="unknown"), today=date(2026, 10, 19)) == [
        event
    ]


def test_statewide_search_and_no_origin_metadata():
    from urllib.parse import parse_qs, urlsplit
    from ca_hpde_tracker.sources.motorsportreg import MotorsportReg
    from ca_hpde_tracker.venues import match_venue

    params = parse_qs(urlsplit(MotorsportReg().search_url(1)).query)
    assert params["region"] == ["CA"]
    assert not {"lat", "lng", "radius"} & params.keys()
    assert "miles" not in match_venue("Thunderhill East").model_dump()
    assert "safety_rating" not in match_venue("Thunderhill East").model_dump()


def test_date_scoped_group_must_match_selected_day(event_factory):
    from ca_hpde_tracker.models import RulesReport, DrivingGroup
    from ca_hpde_tracker.filters import FilterSpec, select_events

    event = event_factory(
        start_date=date(2026, 11, 6),
        end_date=date(2026, 11, 8),
        rules=RulesReport(
            status="verified",
            groups=[
                DrivingGroup(
                    name="Friday group", point_by="required", applies_on=[date(2026, 11, 6)]
                ),
                DrivingGroup(
                    name="Weekend group",
                    point_by="not_required",
                    applies_on=[date(2026, 11, 7), date(2026, 11, 8)],
                ),
            ],
        ),
    )
    assert not select_events(
        [event], FilterSpec(point_by="required", days="weekend"), today=date(2026, 11, 5)
    )
    assert not select_events([event], FilterSpec(point_by="required"), today=date(2026, 11, 7))
