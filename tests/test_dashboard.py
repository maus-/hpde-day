from datetime import date

import pytest
from playwright.sync_api import sync_playwright

from ca_hpde_tracker.filters import FilterSpec, select_events
from ca_hpde_tracker.facts.models import ResolvedEventFacts, ResolvedFact
from ca_hpde_tracker.models import DrivingGroup, DriverRequirement, RulesReport, ScheduleSnapshot


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


def test_dashboard_offline_filters_safe_content_mobile(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard

    events = [
        event_factory(
            event_id="one",
            rules=RulesReport(
                status="verified", groups=[DrivingGroup(name="Green", point_by="required")]
            ),
            price_usd=300,
            facts=ResolvedEventFacts(
                fields={
                    "price": ResolvedFact(
                        state="published", value={"amount": "300", "basis": "day"}
                    )
                }
            ),
            title="</script><script>window.pwned=true</script>",
            group_availability="Novice group sold out",
        ),
        event_factory(
            event_id="two",
            region="SoCal",
            track_canonical="Buttonwillow Raceway Park",
            layout_id="buttonwillow-circuit",
            sound_limit_db=92,
            price_usd=200,
            facts=ResolvedEventFacts(
                fields={
                    "price": ResolvedFact(
                        state="published", value={"amount": "200", "basis": "day"}
                    )
                }
            ),
        ),
    ]
    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=events, usable=True),
        FilterSpec(point_by="required"),
        path,
        today=date(2026, 10, 19),
    )
    page = browser.new_page(viewport={"width": 1366, "height": 900}, offline=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(path.as_uri())
    assert page.locator("tbody tr").count() == 1
    assert page.evaluate("window.pwned") is None
    assert "Novice group sold out" in page.locator("tbody").inner_text()
    page.locator("#reset").click()
    assert page.locator("tbody tr").count() == 2
    page.locator("#region").select_option("socal")
    assert page.locator("tbody tr").count() == 1
    page.locator("#sound").check()
    assert page.locator("tbody tr").count() == 0
    page.locator("#reset").click()
    page.locator('[data-sort="price_usd"]').click()
    assert page.locator("tbody tr").first.get_attribute("data-id") == "two"
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors
    page.close()


def test_browser_python_filter_parity(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard

    events = [
        event_factory(
            event_id=str(i),
            organizer=[
                "SpeedSF",
                "Speed Ventures",
                "SoCal Drivers Club",
                "PCA - Orange Coast",
                "Porsche Owners Club",
            ][i],
            start_date=date(2026, 11, 6),
            rules=RulesReport(
                status="verified", groups=[DrivingGroup(name="Group", point_by=point_by)]
            ),
            sound_limit_db=db,
            porsche_specific=i % 2 == 0,
        )
        for i, (point_by, db) in enumerate(
            [
                ("required", 90),
                ("not_required", 92),
                ("unknown", 103),
                ("required", None),
                ("required", 105),
            ]
        )
    ]
    path = tmp_path / "schedule.html"
    write_dashboard(ScheduleSnapshot(events=events), FilterSpec(), path, today=date(2026, 11, 7))
    page = browser.new_page(offline=True)
    page.goto(path.as_uri())
    filters = [
        FilterSpec(),
        FilterSpec(point_by="required"),
        FilterSpec(point_by="unknown"),
        FilterSpec(passing_zones="unknown"),
        FilterSpec(requirement="unknown"),
        FilterSpec(hide_strict_sound=True),
        FilterSpec(days="weekday"),
        FilterSpec(days="weekend"),
        FilterSpec(porsche_only=True),
        FilterSpec(tracks=["thunderhill-east"]),
        FilterSpec(search="HOOKED"),
        FilterSpec(region="socal"),
        FilterSpec(organizers=["Speed SF", "SDC"]),
        FilterSpec(organizers=["PCA - Orange Coast", "POC"], porsche_only=True),
    ]
    for spec in filters:
        actual = page.evaluate(
            "(f) => DATA.events.filter(e => matches(e,f,DATA.today)).map(e=>e.event_id)",
            spec.model_dump(),
        )
        expected = [e.event_id for e in select_events(events, spec, today=date(2026, 11, 7))]
        assert actual == expected
    page.close()


def test_opened_later_hides_ended_events_in_california(tmp_path, event_factory, browser):
    from datetime import UTC, datetime
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=[event_factory()]), FilterSpec(), path, today=date(2026, 10, 19)
    )
    page = browser.new_page(offline=True)
    page.clock.install(time=datetime(2026, 11, 9, 8, 1, tzinfo=UTC))
    page.goto(path.as_uri())
    assert page.locator("tbody tr").count() == 0
    page.close()


def test_organizer_selection_and_download_match_visible_rows_and_cli(
    tmp_path, event_factory, browser
):
    from datetime import UTC, datetime
    from pathlib import Path
    from icalendar import Calendar
    from ca_hpde_tracker.outputs.calendar import write_calendar
    from ca_hpde_tracker.outputs.html import write_dashboard

    events = [
        event_factory(
            event_id="sf",
            organizer="SpeedSF",
            region="SoCal",
            rules=RulesReport(
                status="verified", groups=[DrivingGroup(name="Green", point_by="required")]
            ),
            title="Café 🚘; track, school\\club\n" * 12,
            notes="Line one\nEND:VEVENT\nBEGIN:VEVENT\nSUMMARY:Not another event",
            registration_url="https://example.com/register?event=1&group=novice",
        ),
        event_factory(
            event_id="sdc",
            organizer="SoCal Drivers Club",
            region="SoCal",
            rules=RulesReport(
                status="verified", groups=[DrivingGroup(name="Green", point_by="required")]
            ),
            start_date=date(2026, 12, 31),
            end_date=date(2027, 1, 1),
        ),
        event_factory(
            event_id="sv",
            organizer="Speed Ventures",
            region="SoCal",
            rules=RulesReport(
                status="verified", groups=[DrivingGroup(name="Green", point_by="required")]
            ),
        ),
        event_factory(event_id="sd", organizer="Speed District", region="NorCal"),
        event_factory(event_id="pca", organizer="PCA - Orange Coast", porsche_specific=True),
        event_factory(event_id="poc", organizer="Porsche Owners Club", porsche_specific=True),
    ]
    snapshot = ScheduleSnapshot(
        events=events, generated_at=datetime(2026, 10, 19, tzinfo=UTC), usable=True
    )
    path = tmp_path / "schedule.html"
    write_dashboard(snapshot, FilterSpec(), path, today=date(2026, 10, 19))
    page = browser.new_page(offline=True, accept_downloads=True)
    page.clock.install(time=datetime(2026, 10, 19, 18, tzinfo=UTC))
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(path.as_uri())
    page.locator("#organizer-filter summary").click()
    page.locator('#organizers input[value="SpeedSF"]').check()
    page.locator('#organizers input[value="SoCal Drivers Club"]').check()
    page.locator("#point-by").select_option("required")
    page.locator("#region").select_option("socal")
    assert page.locator("tbody tr").evaluate_all("rows => rows.map(row => row.dataset.id)") == [
        "sf",
        "sdc",
    ]
    assert "2" in page.locator("#download-ics").inner_text()
    with page.expect_download() as downloaded:
        page.locator("#download-ics").click()
    download = downloaded.value
    assert download.suggested_filename == "hpde_california.ics"
    raw = Path(download.path()).read_bytes()
    calendar = Calendar.from_ical(raw)
    components = calendar.walk("VEVENT")
    assert len(components) == 2
    assert [str(c["UID"]) for c in components] == [
        "sf@ca-hpde-tracker.local",
        "sdc@ca-hpde-tracker.local",
    ]
    assert components[1].decoded("DTEND") == date(2027, 1, 2)
    assert "END:VEVENT\nBEGIN:VEVENT" in str(components[0]["DESCRIPTION"])
    assert all(len(line) <= 75 for line in raw.split(b"\r\n"))
    cli_path = tmp_path / "cli.ics"
    write_calendar(events[:2], cli_path, generated_at=snapshot.generated_at)
    assert raw == cli_path.read_bytes()
    page.locator("#search").fill("No matching organizer or event")
    assert page.locator("#download-ics").is_disabled()
    page.locator("#reset").click()
    assert page.locator("tbody tr").count() == 6
    assert page.locator("#organizers input:checked").count() == 0
    page.set_viewport_size({"width": 360, "height": 900})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors
    page.close()


def test_mixed_group_filters_and_readable_details(tmp_path, event_factory, browser):
    from datetime import UTC, datetime
    from ca_hpde_tracker.outputs.html import write_dashboard

    event = event_factory(
        rules=RulesReport(
            status="verified",
            checked_at=datetime(2026, 10, 19, 19, 57, tzinfo=UTC),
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
                    requirements=[
                        DriverRequirement(
                            kind="no_prior_experience", text="No prior experience required"
                        )
                    ],
                ),
            ],
        )
    )
    path = tmp_path / "schedule.html"
    write_dashboard(ScheduleSnapshot(events=[event]), FilterSpec(), path, today=date(2026, 10, 19))
    page = browser.new_page(offline=True)
    page.goto(path.as_uri())
    assert "ALISO VIEJO" not in page.locator("body").inner_text()
    assert "run-off" not in page.locator("body").inner_text().lower()
    page.locator("#point-by").select_option("required")
    page.locator("#requirement").select_option("no_prior_experience")
    assert page.locator("tbody tr").count() == 0
    page.locator("#requirement").select_option("prior_experience")
    assert page.locator("tbody tr").count() == 1
    page.locator(".event-detail > summary").click()
    assert "Green · matches filters" in page.locator("tbody").inner_text()
    assert "Prior track experience required" in page.locator("tbody").inner_text()
    assert not page.locator("pre").is_visible()
    assert "2026-10-19T" not in page.locator("tbody").inner_text()
    page.locator(".event-detail > .sources-detail > summary").click()
    assert "Rules checked Oct 19, 2026" in page.locator("tbody").inner_text()
    assert not page.locator("pre").is_visible()
    page.get_by_text("Raw extraction (technical)", exact=True).click()
    assert page.locator("pre").is_visible()
    page.close()
