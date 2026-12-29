import base64
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import ValidationError

from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.filters import FilterSpec
from ca_hpde_tracker.models import ScheduleSnapshot

PAGE_URL = "https://schedule.test/"
COUNTER = "https://trackdays.goatcounter.com"
PIXEL = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")


def build(tmp_path, event_factory, **kwargs):
    from ca_hpde_tracker.outputs.html import write_dashboard

    path = tmp_path / "index.html"
    write_dashboard(
        ScheduleSnapshot(
            events=[event_factory(registration_url="https://organizer.test/register")],
            usable=True,
        ),
        FilterSpec(),
        path,
        today=date(2026, 10, 19),
        public=True,
        **kwargs,
    )
    return path.read_text()


def serve(browser, html):
    """Open the page from a web origin, recording what reaches the counter."""
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    hits, elsewhere, errors = [], [], []

    def handle(route):
        url = route.request.url
        if url == PAGE_URL:
            route.fulfill(body=html, content_type="text/html")
        elif url.startswith("file:"):
            route.continue_()
        elif url.startswith(COUNTER + "/count?"):
            hits.append({k: v[0] for k, v in parse_qs(urlsplit(url).query).items()})
            route.fulfill(body=PIXEL, content_type="image/gif")
        else:
            elsewhere.append(url)
            route.abort()

    page.context.route("**/*", handle)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    return page, hits, elsewhere, errors


def counted(page, action):
    with page.expect_request(lambda request: request.url.startswith(COUNTER)):
        action()


def test_page_counts_nothing_unless_a_site_is_configured(tmp_path, event_factory, browser):
    html = build(tmp_path, event_factory)
    assert "goatcounter" not in html
    assert "img-src 'self' data:;" in html
    page, hits, elsewhere, errors = serve(browser, html)
    page.goto(PAGE_URL)
    page.locator("tbody a.register").click()
    page.locator("#download-ics").click()
    page.wait_for_timeout(200)
    assert hits == []
    # The only other request is the organizer's site, opened in its own tab.
    assert elsewhere == ["https://organizer.test/register"]
    assert errors == []


def test_page_counts_a_view_and_the_two_named_clicks(tmp_path, event_factory, browser):
    html = build(tmp_path, event_factory, analytics_site="trackdays")
    assert f"img-src 'self' data: {COUNTER};" in html
    page, hits, elsewhere, errors = serve(browser, html)

    counted(page, lambda: page.goto(PAGE_URL))
    assert len(hits) == 1
    view = hits[0]
    assert view["p"] == "/"
    assert view["t"] == "Next on track · West Coast"
    assert "e" not in view
    assert view["s"] == "1366"

    counted(page, lambda: page.locator("tbody a.register").click())
    assert hits[-1]["p"] == "register/Hooked On Driving"
    assert hits[-1]["e"] == "true"

    counted(page, lambda: page.locator("#download-ics").click())
    assert hits[-1]["p"] == "calendar-download"
    assert hits[-1]["e"] == "true"

    assert len(hits) == 3
    assert elsewhere == ["https://organizer.test/register"]
    # A request the page's own content policy refused would be reported here.
    assert errors == []


def test_page_opened_from_a_file_counts_nothing(tmp_path, event_factory, browser):
    build(tmp_path, event_factory, analytics_site="trackdays")
    page, hits, elsewhere, errors = serve(browser, "")
    page.goto((tmp_path / "index.html").as_uri())
    page.locator("#download-ics").click()
    page.wait_for_timeout(200)
    assert hits == []
    assert errors == []


@pytest.mark.parametrize("site", ["Track Days", "a.evil.test/", "-lead", "trail-", "a" * 64])
def test_site_code_must_be_a_plain_subdomain(site):
    with pytest.raises(ValidationError):
        Settings(goatcounter_site=site)


def test_site_code_comes_from_the_environment_and_blank_means_off(monkeypatch):
    monkeypatch.setenv("CA_HPDE_GOATCOUNTER_SITE", "trackdays")
    assert Settings.from_env().goatcounter_site == "trackdays"
    monkeypatch.setenv("CA_HPDE_GOATCOUNTER_SITE", "")
    assert Settings.from_env().goatcounter_site is None
