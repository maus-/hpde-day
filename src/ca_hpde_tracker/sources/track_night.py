"""SCCA Track Night in America, from SCCA's event finder and its MotorsportReg listing."""

import html
import json
import re

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..venues import match_venue
from .base import Source, SourceContext, SourceResult, make_candidate, rejected
from .motorsportreg import club_events


class TrackNight(Source):
    source_id = "track_night"
    organizer = "SCCA Track Night in America"
    # tracknightinamerica.com/events now redirects here.
    start_url = "https://www.scca.com/events/?program_type=track-night-in-america"
    allowed_hosts = {"www.scca.com", "scca.com", "www.motorsportreg.com", "motorsportreg.com"}
    msr_clubs = r"track night in america"

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        # Each listed event carries a map pin: {"title", "link", "date", "lat", "lng"}.
        pins = soup.select("[data-lgaf-pin]")
        result = ExtractionResult(
            complete=bool(pins) or bool(soup.find(string=re.compile("Track Night in America")))
        )
        for node in pins:
            raw = str(node["data-lgaf-pin"])
            try:
                pin = json.loads(raw)
                title = html.unescape(str(pin["title"]))
                if not re.search(r"track night", title, re.I):
                    continue
                # "Track Night 2027: Las Vegas Motor Speedway – February 21"
                venue = re.sub(r"^.*?:\s*", "", title)
                venue = re.split(r"\s+[–—-]\s+", venue)[0]
                if not match_venue(venue):
                    continue
                result.candidates.append(
                    make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        title,
                        venue,
                        str(pin["date"])[:10],
                        title,
                        url=str(pin["link"]),
                    )
                )
            except (ValueError, KeyError, TypeError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, raw, exc))
        return result

    async def collect(self, context: SourceContext) -> SourceResult:
        result = SourceResult(source_id=self.source_id, complete=True)
        listed = []
        try:
            doc = await context.fetcher.fetch(
                self.start_url, refresh=context.refresh, offline=context.offline
            )
            parsed = self.parse_document(doc)
            listed = [
                c
                for c in parsed.candidates
                if (c.end_date or c.start_date) >= context.today.isoformat()
            ]
            result.reviews.extend(parsed.reviews)
            result.complete = parsed.complete
            result.stale = doc.stale
            result.observed_at = doc.fetched_at
            if not parsed.complete:
                result.warnings.append("SCCA event finder layout not recognized")
        except Exception as exc:
            result.complete = False
            result.warnings.append(f"SCCA event finder: {type(exc).__name__}: {exc}")
        # The same evenings on MotorsportReg carry the checkout link and price.
        checkout = await club_events(context, self, self.msr_clubs)
        result.warnings.extend(checkout.warnings)
        result.reviews.extend(checkout.reviews)
        result.enrichment_complete = checkout.enrichment_complete
        by_day = {}
        for candidate in listed:
            venue = match_venue(candidate.venue)
            by_day[(candidate.start_date, venue.track_canonical if venue else "")] = candidate
        for candidate in checkout.candidates:
            venue = match_venue(candidate.venue)
            key = (candidate.start_date, venue.track_canonical if venue else "")
            if key in by_day:
                candidate.details_url = by_day[key].details_url
            by_day[key] = candidate
        result.candidates = list(by_day.values())
        # Either listing alone is enough to know the schedule.
        result.complete = result.complete or (checkout.complete and bool(checkout.candidates))
        result.recognized_empty = result.complete and not result.candidates
        return result
