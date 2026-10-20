from datetime import date
from ca_hpde_tracker.models import ScheduleSnapshot
from ca_hpde_tracker.filters import FilterSpec


def test_mobile_filter_sheet_and_compact_card(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=[event_factory(registration_url="https://example.com/event")]),
        FilterSpec(),
        path,
        today=date(2026, 10, 19),
        public=True,
    )
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
    page.goto(path.as_uri())
    assert page.locator("#mobile-events article").first.bounding_box()["y"] < 250
    assert page.locator("#mobile-events article").first.bounding_box()["height"] < 210
    page.locator("#toggle-filters").click()
    assert page.locator("#filter-dialog").is_visible()
    assert page.evaluate('document.querySelector("#filter-dialog").open')
    page.locator("#days").select_option("weekend")
    page.locator("#show-events").click()
    assert not page.locator("#filter-dialog").is_visible()
    assert page.locator("#toggle-filters").evaluate("e=>e===document.activeElement")
    assert page.locator("#active-filters button").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()


def test_generic_entry_condition_does_not_erase_membership():
    from ca_hpde_tracker.records import EntryFee

    member = EntryFee(
        amount=380,
        basis="event entry, PCA member",
        conditions="Driver entry",
        quote="PCA members $380",
        source_url="https://example.com/",
    )
    other = EntryFee(
        amount=395,
        basis="event entry, non-PCA member",
        conditions="Driver entry",
        quote="Non-PCA members $395",
        source_url="https://example.com/",
    )
    assert member.conditions == "Member"
    assert other.conditions == "Non-member"


def test_mobile_does_not_relabel_member_fee_from_surcharge_sentence(
    tmp_path, event_factory, browser
):
    from ca_hpde_tracker.outputs.html import write_dashboard

    event = event_factory(
        entry_options=[
            {
                "amount": "150",
                "basis": "event",
                "conditions": "The listed price is for SCCA members. Non-members require an additional $25 Weekend Membership.",
                "is_floor": False,
            }
        ]
    )
    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=[event]), FilterSpec(), path, today=date(2026, 10, 19), public=True
    )
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
    page.goto(path.as_uri())
    assert "Non-member" not in page.locator(".card-fees").inner_text()
    page.close()


def test_mobile_entry_keeps_solo_condition(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard
    from ca_hpde_tracker.models import RulesReport, DrivingGroup, DriverRequirement

    event = event_factory(
        rules=RulesReport(
            groups=[
                DrivingGroup(
                    name="Green",
                    requirements=[
                        DriverRequirement(
                            kind="minimum_track_days",
                            text="At least four track days required to drive solo",
                            minimum_track_days=4,
                            condition="to drive solo",
                        )
                    ],
                )
            ]
        )
    )
    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=[event]), FilterSpec(), path, today=date(2026, 10, 19), public=True
    )
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
    page.goto(path.as_uri())
    assert "4+ track days for solo" in page.locator("#mobile-events article").inner_text()
    page.close()
