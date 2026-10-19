from datetime import date

import pytest
from playwright.sync_api import sync_playwright

from ca_hpde_tracker.filters import FilterSpec, select_events
from ca_hpde_tracker.models import ScheduleSnapshot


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
            instruction_available=True,
            price_usd=300,
            title="</script><script>window.pwned=true</script>",
            group_availability="Novice group sold out",
        ),
        event_factory(
            event_id="two",
            region="SoCal",
            track_canonical="Buttonwillow Raceway Park",
            layout_id="buttonwillow-circuit",
            instruction_available=None,
            sound_limit_db=92,
            price_usd=200,
        ),
    ]
    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=events, usable=True),
        FilterSpec(novice_only=True),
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
            start_date=date(2026, 11, 6),
            instruction_available=novice,
            sound_limit_db=db,
            porsche_specific=i % 2 == 0,
        )
        for i, (novice, db) in enumerate(
            [(True, 90), (False, 92), (None, 103), (True, None), (True, 105)]
        )
    ]
    path = tmp_path / "schedule.html"
    write_dashboard(ScheduleSnapshot(events=events), FilterSpec(), path, today=date(2026, 11, 7))
    page = browser.new_page(offline=True)
    page.goto(path.as_uri())
    filters = [
        FilterSpec(),
        FilterSpec(novice_only=True),
        FilterSpec(hide_strict_sound=True),
        FilterSpec(days="weekday"),
        FilterSpec(days="weekend"),
        FilterSpec(porsche_only=True),
        FilterSpec(tracks=["thunderhill-east"]),
        FilterSpec(search="HOOKED"),
        FilterSpec(region="socal"),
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
