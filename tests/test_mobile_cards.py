from datetime import date

from ca_hpde_tracker.models import ScheduleSnapshot
from ca_hpde_tracker.filters import FilterSpec


def test_mobile_events_visible_before_advanced_filters(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=[event_factory(registration_url="https://example.com/register")]),
        FilterSpec(),
        path,
        today=date(2026, 10, 19),
    )
    page = browser.new_page(offline=True, viewport={"width": 360, "height": 900})
    page.goto(path.as_uri())
    assert not page.locator("#advanced-filters").is_visible()
    assert page.locator("#mobile-events article").first.is_visible()
    assert page.locator("#mobile-events article a.register").bounding_box()["y"] < 900
    assert "California events, passing rules" not in page.locator("header").inner_text()
    page.locator("#toggle-filters").click()
    page.locator("#close-filters").click()
    page.locator('[data-region="socal"]').click()
    assert page.locator("#mobile-events article").count() == 0
    page.locator("#active-filters button").first.click()
    assert page.locator("#mobile-events article").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.close()
