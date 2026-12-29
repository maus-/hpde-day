"""Organizer calendars with nothing coming up: told apart from calendars that were not read."""

from datetime import date
from types import SimpleNamespace

import pytest

from ca_hpde_tracker.cache import Cache
from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.extraction.openai import Extractor
from ca_hpde_tracker.fetch import FetchDocument
from ca_hpde_tracker.models import EMPTY_STATE
from ca_hpde_tracker.sources.base import SourceContext, SourceResult
from ca_hpde_tracker.sources.official import (
    OFFICIAL_CONFIGS,
    UNDATED,
    UNREAD,
    ListedEvent,
    OfficialSchedule,
    OrganizerConfig,
    OrganizerSource,
    calendar_outlook,
    organizer_source,
)

TODAY = date(2026, 12, 28)
SCHEDULE = "https://example.com/calendar"
# Wording taken from organizers' pages as they stood at the end of the 2026 season.
SEASON_OVER = "<h2>TMR 2026 Events</h2><p>Sept 26th - Saturday AutoX Event - Sonoma Raceway</p><p>Nov 6th - Friday Open Track and Test Day - Sonoma Raceway</p>"
NEXT_SEASON = (
    "<p>WILLOW SPRINGS 2.5 MILE ROAD COURSE january 27, 2027 EARLY BIRD PRICING $325.00</p>"
)


@pytest.mark.parametrize(
    "text,outlook",
    [
        ("TMR 2026 Events Sept 26th - Saturday AutoX Nov 6th - Friday Open Track", "past"),
        (
            "CALENDAR Thunderhill Raceway West March 14, 2026 Sonoma Raceway November 15, 2026",
            "past",
        ),
        ("2026 DE Schedule May 1st – Buttonwillow Raceway, Classic Track", "past"),
        ("Laguna Seca 10/24/2026 Sonoma 11/15/26", "past"),
        ("WILLOW SPRINGS 2.5 MILE ROAD COURSE january 27, 2027", "upcoming"),
        ("Thunderhill 1/31/2027", "upcoming"),
        ("Season finale December 30, 2026 at Buttonwillow", "upcoming"),
        # No year anywhere: a date a month out is taken as coming, one nine months out as gone.
        ("Next up: Jan 31 at Thunderhill", "upcoming"),
        ("Thanks to everyone who came out on Sept 26th", "past"),
        # A calendar drawn as an image, or loaded by a widget, leaves no dates in the text.
        ("Less traffic. More clean laps. 2026 Calendar Photos Videos FAQ", "undated"),
        ("Welcome to our club", "undated"),
        # Years inside link and image addresses are not dates on the page.
        ("Track days [image: logo; https://example.com/uploads/2027/01/logo.png]", "undated"),
        ("Rules [link: /s/Tech-Form-2027.pdf] 2025 season recap", "past"),
    ],
)
def test_dates_written_on_a_page_say_whether_anything_is_coming(text, outlook):
    assert calendar_outlook(text, TODAY) == outlook


class Model:
    """Stands in for the model: answers with `events` and counts how often it is asked."""

    def __init__(self, events=()):
        self.events, self.asked = list(events), 0

    @property
    def responses(self):
        return self

    async def parse(self, **kwargs):
        self.asked += 1
        return SimpleNamespace(
            status="completed", output_parsed=OfficialSchedule(events=self.events)
        )


def source_and_context(tmp_path, model):
    settings = Settings(openai_key="test")
    extractor = Extractor(settings, Cache(tmp_path), client=model)
    source = OrganizerSource(OrganizerConfig("club", "Club", SCHEDULE))
    return source, SourceContext(None, extractor, settings, TODAY)


def page(html, url=SCHEDULE):
    return FetchDocument(url=url, content=html.encode())


@pytest.mark.parametrize(
    "html",
    [
        "<h1>Track Events</h1><p>No events at the moment</p>",
        "<p>No events are currently scheduled. Check back soon.</p>",
        SEASON_OVER,
    ],
)
async def test_a_calendar_with_nothing_coming_is_read_as_empty(tmp_path, html):
    source, context = source_and_context(tmp_path, Model())
    result = await source.discover(page(html), context)
    assert result.complete and not result.candidates and not result.warnings


async def test_a_page_without_dates_is_not_taken_for_an_empty_calendar(tmp_path):
    source, context = source_and_context(tmp_path, Model())
    result = await source.discover(page("<h1>2026 Calendar</h1><img src='cal.jpg'>"), context)
    assert not result.complete and result.warnings == [UNDATED]


async def test_an_empty_answer_for_a_schedule_showing_dates_is_asked_again(tmp_path):
    flaky = Model()
    source, context = source_and_context(tmp_path, flaky)
    first = await source.discover(page(NEXT_SEASON), context)
    assert not first.complete and first.warnings == [UNREAD]

    flaky.events = [
        ListedEvent(
            title="Open track day",
            start_date=date(2027, 1, 27),
            end_date=date(2027, 1, 27),
            venue="Willow Springs International Raceway",
            event_format="car_open_track",
            details_url=SCHEDULE,
            source_quote="WILLOW SPRINGS 2.5 MILE ROAD COURSE january 27, 2027",
        )
    ]
    second = await source.discover(page(NEXT_SEASON), context)
    assert flaky.asked == 2
    assert [c.start_date for c in second.candidates] == ["2027-01-27"]

    # A good answer is kept: the same page costs nothing the third time.
    await source.discover(page(NEXT_SEASON), context)
    assert flaky.asked == 2


async def test_settled_answers_are_not_asked_again(tmp_path):
    model = Model()
    source, context = source_and_context(tmp_path, model)
    linked = "https://example.com/event/drift-night"
    for _ in range(2):
        # An empty calendar, a calendar with no dates, and a linked page that is not a
        # track day: none of these is worth a second call.
        await source.discover(page(SEASON_OVER), context)
        await source.discover(page("<h1>2026 Calendar</h1>"), context)
        await source.discover(page("<p>Drift night, January 9, 2027</p>", linked), context)
    assert model.asked == 3


async def test_an_empty_calendar_does_not_send_the_tracker_to_its_old_event_pages(tmp_path):
    class Fetcher:
        allowed_hosts: set[str] = set()
        requested: list[str] = []

        async def fetch(self, url, **kwargs):
            self.requested.append(url)
            return page(
                SEASON_OVER
                + "<a href='/events/sept-26'>Sept 26</a><a href='/events/nov-6'>Nov 6</a>"
            )

    source, context = source_and_context(tmp_path, Model())
    context.fetcher = Fetcher()
    result = await source.collect(context)
    assert result.recognized_empty and Fetcher.requested == [SCHEDULE]


def test_an_empty_calendar_is_reported_as_no_events_posted(tmp_path):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    repo.apply_source(SourceResult(source_id="quiet", complete=True, recognized_empty=True), [], [])
    repo.apply_source(SourceResult(source_id="unread", complete=False, warnings=[UNDATED]), [], [])
    states = {h.source_id: (h.state, h.stale) for h in repo.list_health()}
    assert states == {"quiet": (EMPTY_STATE, False), "unread": ("unavailable", True)}


POC_HOME = "https://porscheclub.com/performance-driving-series/"
POC_SEASON = "https://porscheclub.com/2027-schedule/"
POC_MENU = f"""<nav><a href="https://porscheclub.com/schedule/">Event Run Schedule</a>
<a href="https://porscheclub.com/2025-schedule/">2025 Event Schedule/Results</a>
<a href="{POC_SEASON}">2027 Event Schedule/Results</a></nav>
<h1>Performance Driving Series</h1><p>This is the Driver Education program.</p>"""
POC_TABLE = """<table class="schedule-table">
<tr><th>Track</th><th>Start Date</th><th>End Date</th><th>Sprint Trophy</th><th>Red Cup</th><th>Orange Cup</th><th>TT</th><th>PDS</th></tr>
<tr><td>Banquet - Porsche Irvine</td><td>1/16/2027</td><td>1/16/2027</td><td></td><td></td><td></td><td></td><td></td></tr>
<tr><td>Spring Mountain - Charleston Peak - North</td><td>2/19/2027</td><td>2/21/2027</td><td>1-2</td><td>1-2</td><td>1-2-3</td><td>1-2</td><td>1-2</td></tr>
<tr><td>Buttonwillow - CCW - Classic</td><td>3/6/2027</td><td>3/7/2027</td><td></td><td>3-4</td><td>4-5-6</td><td>3-4</td><td>3-4</td></tr>
<tr><td>Laguna Seca (Race Only – with Porsche Sprint Challange NA)</td><td>4/9/2027</td><td>4/11/2027</td><td>3-4</td><td>5-6</td><td>7-8-9</td><td></td><td></td></tr>
<tr><td>Chuckwalla CW (TT, PDS, MSF Level 2)</td><td>4/24/2027</td><td>4/25/2027</td><td></td><td></td><td></td><td>5-6</td><td>5-6</td></tr>
<tr><td>Willow Springs (PCASD joining us)</td><td>5/14/2027</td><td>5/16/2027</td><td>5-6</td><td>7-8</td><td>10-11-12</td><td>7-8</td><td></td></tr>
<tr><td>Buttonwillow - Circuit (PCASD joining us)</td><td>10/9/2027</td><td>10/10/2027</td><td></td><td>13-14</td><td>19-20-21</td><td>13-14</td><td>9-10</td></tr>
<tr><td>Apex Motor Club</td><td>12/11/2027</td><td>12/12/2027</td><td></td><td>17-18</td><td>25-26-27</td><td>17-18</td><td>13-14</td></tr>
</table>"""


class ClubSite:
    """The club's pages, and an empty MotorsportReg listing for every state."""

    allowed_hosts: set[str] = set()

    def __init__(self, season=POC_TABLE):
        self.pages = {POC_HOME: POC_MENU, POC_SEASON: season}
        self.requested: list[str] = []

    async def fetch(self, url, **kwargs):
        self.requested.append(url)
        if "/api/calendar/events/" in url:
            return FetchDocument(url=url, content=b'{"events": [], "totalRecords": 0}')
        return page(self.pages[url], url)


def poc(tmp_path, site, today=TODAY):
    config = next(c for c in OFFICIAL_CONFIGS if c.source_id == "poc")
    # No extractor: reaching the model would raise.
    context = SourceContext(site, None, Settings(cache_dir=tmp_path), today, shared={})
    return organizer_source(config), context


async def test_porsche_owners_club_season_is_read_from_its_schedule_table(tmp_path):
    from ca_hpde_tracker.models import Event
    from ca_hpde_tracker.normalize import normalize

    site = ClubSite()
    source, context = poc(tmp_path, site)
    result = await source.collect(context)
    # A weekend at a track the venue list does not know is named, not dropped silently.
    assert result.complete and result.warnings == ["Track not in the venue list: Apex Motor Club"]
    # Only the weekends with a Performance Driving Series entry are track days to list.
    assert [(c.start_date, c.end_date, c.title) for c in result.candidates] == [
        (
            "2027-02-19",
            "2027-02-21",
            "Performance Driving Series — Spring Mountain - Charleston Peak - North",
        ),
        ("2027-03-06", "2027-03-07", "Performance Driving Series — Buttonwillow - CCW - Classic"),
        ("2027-04-24", "2027-04-25", "Performance Driving Series — Chuckwalla CW"),
        ("2027-10-09", "2027-10-10", "Performance Driving Series — Buttonwillow - Circuit"),
    ]
    assert all(
        c.details_url == POC_SEASON and c.official_source_url == POC_HOME for c in result.candidates
    )
    assert all(isinstance(normalize(c, today=TODAY), Event) for c in result.candidates)
    # Past seasons in the menu are not fetched.
    assert not any("2025-schedule" in url for url in site.requested)


async def test_porsche_owners_club_finished_season_is_an_empty_calendar(tmp_path):
    source, context = poc(tmp_path, ClubSite(), today=date(2027, 11, 1))
    result = await source.collect(context)
    assert result.recognized_empty and not result.candidates


async def test_porsche_owners_club_changed_table_is_not_an_empty_calendar(tmp_path):
    source, context = poc(tmp_path, ClubSite(season="<p>Schedule coming soon</p>"))
    result = await source.collect(context)
    assert not result.complete and not result.recognized_empty
    assert result.warnings == ["Season schedule table not recognised"]
