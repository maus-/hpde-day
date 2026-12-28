"""West Coast coverage and the structured listings that replaced fragile page reading."""

import json
from datetime import date
from pathlib import Path

import pytest

from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.fetch import FetchDocument
from ca_hpde_tracker.models import Event, ReviewItem
from ca_hpde_tracker.sources.base import SourceContext, SourceResult

TODAY = date(2026, 12, 27)
EMPTY_LISTING = json.dumps({"events": [], "totalRecords": 0}).encode()


def fixture(name):
    path = Path(__file__).parent / "fixtures/live"
    meta = json.loads((path / f"{name}.json").read_text())
    return FetchDocument(**meta, content=(path / f"{name}.html").read_bytes())


class ListingFetcher:
    """Serves saved MotorsportReg listings by state; every other URL is `pages` or fails."""

    def __init__(self, states=("ca", "nv", "wa"), pages=None):
        self.states, self.pages, self.requested = states, pages or {}, []

    async def fetch(self, url, **kwargs):
        self.requested.append(url)
        if "/api/calendar/events/" in url:
            state = url.split("region=")[1][:2].lower()
            page = int(url.split("page=")[1].split("&")[0])
            if state in self.states and page == 1:
                saved = fixture(f"msr-{state}")
                payload = json.loads(saved.content)
                # One saved page stands for the whole listing.
                payload["totalRecords"] = len(payload["events"])
                return FetchDocument(
                    url=url, content=json.dumps(payload).encode(), fetched_at=saved.fetched_at
                )
            return FetchDocument(url=url, content=EMPTY_LISTING)
        if url in self.pages:
            return self.pages[url]
        raise RuntimeError("not served in this test")


def context(fetcher, tmp_path, shared=None):
    return SourceContext(
        fetcher,
        None,  # no extractor: any model call would fail the test
        Settings(cache_dir=tmp_path, max_details=0),
        TODAY,
        shared=shared if shared is not None else {},
    )


@pytest.mark.parametrize(
    "written,state",
    [("ca ", "CA"), ("NEVADA", "NV"), ("Wa", "WA"), ("Oregon", "OR"), ("Texas", "TEXAS")],
)
def test_organizer_typed_states_are_normalized(written, state):
    from ca_hpde_tracker.sources.motorsportreg import row_state

    assert row_state({"vchRegion": written}) == state


def test_washington_listing_is_read_and_non_lapping_days_are_screened():
    from ca_hpde_tracker.normalize import normalize
    from ca_hpde_tracker.sources.motorsportreg import MotorsportReg

    result = MotorsportReg(("WA",)).parse_document(fixture("msr-wa"))
    assert result.complete and len(result.candidates) == 100
    events = [normalize(c, today=TODAY) for c in result.candidates]
    kept = [e for e in events if isinstance(e, Event)]
    assert {e.region for e in kept} == {"Northwest"}
    assert {e.track_canonical for e in kept} >= {"Pacific Raceways", "The Ridge Motorsports Park"}
    # Competition licensing schools are listed as "Open Track" but are not track days.
    licensing = [
        e for c, e in zip(result.candidates, events, strict=True) if "Race Licensing" in c.title
    ]
    assert licensing and all(isinstance(e, ReviewItem) for e in licensing)
    assert not any("licens" in e.title.lower() for e in kept)


def test_default_open_listing_leaves_california_and_first_party_clubs_alone():
    from ca_hpde_tracker.sources.registry import build_sources

    listing = next(s for s in build_sources(Settings()) if s.source_id == "motorsportreg")
    assert listing.parse_document(fixture("msr-ca")).candidates == []
    # Nevada: Speed Ventures, Track Night and Audi SoCal each have their own connector.
    assert listing.parse_document(fixture("msr-nv")).candidates == []
    assert len(listing.parse_document(fixture("msr-wa")).candidates) == 100


async def test_speedsf_comes_from_its_structured_listing_with_real_years(tmp_path):
    from ca_hpde_tracker.normalize import normalize
    from ca_hpde_tracker.sources.speedsf import SpeedSF

    fetcher = ListingFetcher()
    result = await SpeedSF().collect(context(fetcher, tmp_path))
    assert result.complete and len(result.candidates) == 15
    assert {c.organizer for c in result.candidates} == {"SpeedSF"}
    assert all(c.start_date.startswith("2027-") for c in result.candidates)
    assert all("motorsportreg.com/events/" in c.registration_url for c in result.candidates)
    assert all(isinstance(normalize(c, today=TODAY), Event) for c in result.candidates)
    # The schedule page, which prints no years, was not needed.
    assert not any("speedsf.com" in url for url in fetcher.requested)


async def test_one_listing_request_per_state_is_shared_by_every_source(tmp_path):
    from ca_hpde_tracker.sources.motorsportreg import MotorsportReg
    from ca_hpde_tracker.sources.speedsf import SpeedSF

    fetcher, shared = ListingFetcher(), {}
    await MotorsportReg().collect(context(fetcher, tmp_path, shared))
    first = len(fetcher.requested)
    await SpeedSF().collect(context(fetcher, tmp_path, shared))
    assert first == 5  # CA, OR, WA, NV, AZ
    assert len(fetcher.requested) == first


async def test_curated_organizer_survives_its_website_being_down(tmp_path):
    from ca_hpde_tracker.sources.official import OFFICIAL_CONFIGS, OrganizerSource

    config = next(c for c in OFFICIAL_CONFIGS if c.source_id == "lightspeed")
    result = await OrganizerSource(config).collect(context(ListingFetcher(), tmp_path))
    assert result.complete and len(result.candidates) == 10
    assert {c.organizer for c in result.candidates} == {"LightSpeed Track Events"}
    assert any("calendar unavailable" in w for w in result.warnings)


async def test_curated_organizer_with_a_listing_spends_no_model_call(tmp_path):
    from ca_hpde_tracker.sources.official import OFFICIAL_CONFIGS, OrganizerSource

    config = next(c for c in OFFICIAL_CONFIGS if c.source_id == "golden_gate_lotus")
    page = FetchDocument(url=config.schedule_url, content=b"<h1>Track days</h1><p>2027 dates</p>")
    fetcher = ListingFetcher(pages={config.schedule_url: page})
    # context() has no extractor, so reaching the model would raise.
    result = await OrganizerSource(config).collect(context(fetcher, tmp_path))
    assert result.complete and len(result.candidates) == 5
    assert not any("OPENAI" in w or "not confirmed" in w for w in result.warnings)


async def test_curated_organizer_without_a_listing_still_fails_loudly(tmp_path):
    from ca_hpde_tracker.sources.official import OFFICIAL_CONFIGS, OrganizerSource

    config = next(c for c in OFFICIAL_CONFIGS if c.source_id == "poc")
    with pytest.raises(RuntimeError):
        await OrganizerSource(config).collect(context(ListingFetcher(), tmp_path))


def test_speed_district_cards_link_to_event_pages_under_either_path():
    from ca_hpde_tracker.sources.speed_district import SpeedDistrict

    result = SpeedDistrict().parse_document(fixture("sd-events-2027"))
    assert result.complete and not result.reviews
    assert len(result.candidates) == 10
    first = min(result.candidates, key=lambda c: c.start_date)
    assert first.start_date == "2027-01-23"
    assert first.registration_url == (
        "https://speeddistrict.com/events/buttonwillow-raceway-the-circuit-january-23-2027/"
    )
    # The earlier /eventz/ cards still parse.
    assert SpeedDistrict().parse_document(fixture("sd-events")).candidates


def test_nasa_finder_lists_hpde_weekends_without_a_model():
    from ca_hpde_tracker.normalize import normalize
    from ca_hpde_tracker.sources.nasa import Nasa

    result = Nasa().parse_document(fixture("nasa-arizona"))
    assert result.complete and not result.reviews
    assert len(result.candidates) == 9
    assert not any("Banquet" in c.title for c in result.candidates)
    assert {c.organizer for c in result.candidates} == {"NASA Arizona"}
    events = {c.start_date: normalize(c, today=TODAY) for c in result.candidates}
    assert all(isinstance(e, Event) for e in events.values())
    assert events["2027-04-17"].layout_id == "firebird-west"
    assert events["2027-06-05"].layout_id == "firebird-east"
    assert events["2027-01-29"].end_date == date(2027, 1, 31)
    assert events["2027-01-29"].track_canonical == "Podium Club at Attesa"
    assert events["2027-02-27"].region == "SoCal"  # crossover weekend at Chuckwalla
    opening = next(c for c in result.candidates if c.start_date == "2027-02-27")
    assert opening.registration_status == "Upcoming"
    assert opening.registration_url == "https://members.drivenasa.com/events/5501"


async def test_nasa_reads_each_western_region_once_and_lists_a_shared_weekend_once(tmp_path):
    from ca_hpde_tracker.sources.nasa import REGIONS, Nasa

    class Fetcher:
        requested: list[str] = []

        async def fetch(self, url, **kwargs):
            self.requested.append(url)
            saved = fixture("nasa-arizona")
            return FetchDocument(url=url, content=saved.content, fetched_at=saved.fetched_at)

    fetcher = Fetcher()
    result = await Nasa().collect(context(fetcher, tmp_path))
    assert len(fetcher.requested) == len(REGIONS) == 5
    assert result.complete and len(result.candidates) == 9


def test_track_night_is_read_from_the_scca_finder():
    from ca_hpde_tracker.normalize import normalize
    from ca_hpde_tracker.sources.track_night import TrackNight

    source = TrackNight()
    assert "scca.com" in source.start_url
    result = source.parse_document(fixture("track-night"))
    assert result.complete and len(result.candidates) == 1
    event = normalize(result.candidates[0], today=TODAY)
    assert isinstance(event, Event)
    assert (event.start_date, event.track_canonical, event.region) == (
        date(2027, 2, 21),
        "Las Vegas Motor Speedway",
        "Southwest",
    )
    assert event.organizer == "SCCA Track Night in America"


async def test_track_night_uses_the_checkout_link_and_keeps_the_scca_page(tmp_path):
    from ca_hpde_tracker.sources.track_night import TrackNight

    source = TrackNight()
    fetcher = ListingFetcher(pages={source.start_url: fixture("track-night")})
    result = await source.collect(context(fetcher, tmp_path))
    assert result.complete and len(result.candidates) == 1
    event = result.candidates[0]
    assert "motorsportreg.com/events/" in event.registration_url
    assert event.details_url.startswith("https://www.scca.com/event/")
    assert event.organizer == "SCCA Track Night in America"


async def test_track_night_still_lists_events_when_the_finder_is_down(tmp_path):
    from ca_hpde_tracker.sources.track_night import TrackNight

    result = await TrackNight().collect(context(ListingFetcher(), tmp_path))
    assert result.complete and len(result.candidates) == 1
    assert any("SCCA event finder" in w for w in result.warnings)


def test_a_replaced_connector_hands_its_events_to_its_successor(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    url = "https://members.drivenasa.com/events/5501"
    old = event_factory(
        registration_url=url, source_ids=["nasa_socal"], observation_keys=["nasa_socal:1"]
    )
    repo.apply_source(SourceResult(source_id="nasa_socal", complete=True), [old], [])
    uid = repo.list_events()[0].event_id

    repo.retire_source("nasa_socal")
    assert repo.list_health() == []
    new = event_factory(registration_url=url, source_ids=["nasa"], observation_keys=["nasa:1"])
    repo.apply_source(SourceResult(source_id="nasa", complete=True), [new], [])

    events = repo.list_events()
    assert [e.event_id for e in events] == [uid]  # same calendar identity
    assert events[0].source_ids == ["nasa"] and not events[0].unconfirmed


def test_nasa_weekend_without_a_name_is_still_listed():
    from ca_hpde_tracker.sources.nasa import Nasa

    result = Nasa().parse_document(fixture("nasa-norcal"))
    assert result.complete and not result.reviews
    unnamed = next(c for c in result.candidates if c.start_date == "2027-03-12")
    assert unnamed.title == "NASA NorCal at Sonoma Raceway"
    assert unnamed.end_date == "2027-03-14"
    assert unnamed.registration_url == "https://members.drivenasa.com/events/5545"
    assert {c.organizer for c in result.candidates} == {"NASA NorCal"}


async def test_an_organizers_own_page_and_its_listing_show_one_event(tmp_path):
    from ca_hpde_tracker.sources.official import OFFICIAL_CONFIGS, OrganizerSource

    config = next(c for c in OFFICIAL_CONFIGS if c.source_id == "ongrid")
    listed = json.loads(fixture("msr-ca").content)["events"]
    row = next(e for e in listed if e["vchClubName"] == "OnGrid")
    own = "https://www.ongridtrack.com/event-registration/own-checkout"
    schema = {
        "@type": "Event",
        "name": "OnGrid track day " + row["vchTrackName"],
        "startDate": row["dteStart"],
        "endDate": row["dteEnd"],
        "location": {"name": row["vchTrackName"]},
        "url": own,
    }
    page = FetchDocument(
        url=config.schedule_url,
        content=('<script type="application/ld+json">' + json.dumps(schema) + "</script>").encode(),
    )
    fetcher = ListingFetcher(pages={config.schedule_url: page})
    result = await OrganizerSource(config).collect(context(fetcher, tmp_path))
    that_day = [c for c in result.candidates if c.start_date == row["dteStart"][:10]]
    assert [c.registration_url for c in that_day] == [own]
    assert len(result.candidates) == 2  # OnGrid's other listed day is added
