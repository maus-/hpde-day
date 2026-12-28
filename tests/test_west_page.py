from datetime import date

from ca_hpde_tracker.filters import FilterSpec
from ca_hpde_tracker.models import ScheduleSnapshot


def west_events(event_factory):
    return [
        event_factory(event_id="norcal"),
        event_factory(
            event_id="northwest",
            region="Northwest",
            track_canonical="Pacific Raceways",
            layout_id="pacific",
            track_config=None,
            organizer="ProFormance Racing School",
        ),
        event_factory(
            event_id="socal",
            region="SoCal",
            track_canonical="Buttonwillow Raceway Park",
            layout_id="buttonwillow-circuit",
            track_config="The Circuit",
            organizer="Speed Ventures",
        ),
        event_factory(
            event_id="southwest",
            region="Southwest",
            track_canonical="Firebird Motorsports Park",
            layout_id="firebird-east",
            track_config="East",
            organizer="NASA Arizona",
        ),
    ]


def build(tmp_path, event_factory, name="schedule.html", **filters):
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / name
    write_dashboard(
        ScheduleSnapshot(events=west_events(event_factory), usable=True),
        FilterSpec(**filters),
        path,
        today=date(2026, 10, 19),
        public=True,
    )
    return path


def test_each_region_filters_and_is_drawn_on_its_side_of_the_line(tmp_path, event_factory, browser):
    path = build(tmp_path, event_factory)
    page = browser.new_page(viewport={"width": 1366, "height": 900}, offline=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(path.as_uri())
    assert page.locator("tbody tr").count() == 4
    for region, track in [
        ("northwest", "Pacific Raceways"),
        ("norcal", "Thunderhill"),
        ("socal", "Buttonwillow"),
        ("southwest", "Firebird"),
    ]:
        page.locator("#region").select_option(region)
        assert page.locator("tbody tr").count() == 1
        assert track in page.locator("tbody tr").inner_text()
        assert page.locator(f"tbody .date-block.{region}").count() == 1
    page.locator("#region").select_option("all")
    # North of the line: NorCal beside it, the Northwest beyond. South: SoCal, then the Southwest.
    assert page.locator(".wk .up i").evaluate_all("nodes => nodes.map(n => n.className)") == [
        "norcal",
        "northwest",
    ]
    assert page.locator(".wk .down i").evaluate_all("nodes => nodes.map(n => n.className)") == [
        "socal",
        "southwest",
    ]
    assert page.locator(".lanes").inner_text().split() == [
        "Northwest",
        "NorCal",
        "SoCal",
        "Southwest",
    ]
    # States outside California are named beside the region.
    assert "Northwest · WA" in page.locator("tbody").inner_text()
    assert "Southwest · AZ" in page.locator("tbody").inner_text()
    assert "NorCal · CA" not in page.locator("tbody").inner_text()
    assert errors == []
    page.close()


def test_a_california_only_schedule_shows_no_empty_lanes(tmp_path, event_factory, browser):
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / "schedule.html"
    write_dashboard(
        ScheduleSnapshot(events=west_events(event_factory)[::2], usable=True),
        FilterSpec(),
        path,
        today=date(2026, 10, 19),
        public=True,
    )
    page = browser.new_page(viewport={"width": 1366, "height": 900}, offline=True)
    page.goto(path.as_uri())
    assert page.locator(".lanes").inner_text().split() == ["NorCal", "SoCal"]
    page.close()


def test_the_chosen_region_is_remembered_on_the_next_visit(tmp_path, event_factory, browser):
    path = build(tmp_path, event_factory)
    context = browser.new_context(viewport={"width": 390, "height": 844}, offline=True)
    page = context.new_page()
    page.clock.set_fixed_time("2026-10-19T18:00:00Z")
    page.goto(path.as_uri())
    assert page.locator("#mobile-events article").count() == 4
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator('[data-region="northwest"]').click()
    assert page.locator("#mobile-events article").count() == 1

    page.reload()
    assert page.locator("#region").input_value() == "northwest"
    assert page.locator("#mobile-events article").count() == 1
    assert page.locator('[data-region="northwest"]').get_attribute("aria-pressed") == "true"

    # Clearing the filter is remembered too.
    page.locator("#active-filters button").first.click()
    page.reload()
    assert page.locator("#mobile-events article").count() == 4
    context.close()


def test_a_page_built_for_one_region_ignores_and_keeps_the_saved_choice(
    tmp_path, event_factory, browser
):
    everything = build(tmp_path, event_factory)
    socal = build(tmp_path, event_factory, name="socal.html", region="socal")
    context = browser.new_context(viewport={"width": 1366, "height": 900}, offline=True)
    page = context.new_page()
    page.clock.set_fixed_time("2026-10-19T18:00:00Z")
    page.goto(everything.as_uri())
    page.locator("#region").select_option("southwest")
    page.goto(socal.as_uri())
    assert page.locator("#region").input_value() == "socal"
    page.goto(everything.as_uri())
    assert page.locator("#region").input_value() == "southwest"
    context.close()
