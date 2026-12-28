"""NASA's public event finder: one structured listing per region, no model call."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..venues import match_venue
from .base import Source, SourceContext, SourceResult, make_candidate, rejected

# Region ids from the finder's own region filter.
REGIONS = {
    1: "NASA SoCal",
    2: "NASA NorCal",
    3: "NASA Arizona",
    53: "NASA Northwest",
    54: "NASA Nevada",
}


class Nasa(Source):
    source_id = "nasa"
    organizer = "NASA"
    start_url = "https://members.drivenasa.com/events"
    allowed_hosts = {"members.drivenasa.com"}

    def seed_urls(self, context: SourceContext) -> list[str]:
        return [f"{self.start_url}?region_id={region}" for region in REGIONS]

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        region = re.search(r"region_id=(\d+)", doc.url)
        organizer = REGIONS.get(int(region[1]), self.organizer) if region else self.organizer
        # The finder page itself, with or without events, carries the region filter.
        result = ExtractionResult(complete=soup.select_one("#event-type-select") is not None)
        for card in soup.select(".event-card"):
            # An unnamed weekend has no title line; its date line carries the link.
            named = card.select_one(".link a[href]")
            link = named or card.select_one('a[href^="/events/"]')
            stamp = card.select_one(".display-name")
            place = card.select_one(".at p")
            kinds = card.select_one(".info-text")
            text = card.get_text(" ", strip=True)
            if not text:
                continue  # the finder ends each region with an empty placeholder card
            try:
                if link is None or stamp is None or place is None:
                    raise ValueError("Event card missing title, date or venue")
                offered = kinds.get_text(" ", strip=True) if kinds else ""
                # Banquets, race-only weekends and championships are not driver education.
                if not re.search(r"\bHPDE\b|open track", offered, re.I):
                    continue
                venue = re.sub(r"^At\s+", "", place.get_text(" ", strip=True))
                title = (
                    re.sub(r"^#\d+\s*", "", named.get_text(" ", strip=True))
                    if named
                    else f"{organizer} at {venue}"
                )
                if not match_venue(venue):
                    continue
                url = urljoin(doc.url, str(link["href"]))
                event = make_candidate(
                    doc,
                    self.source_id,
                    organizer,
                    title,
                    # Firebird's course is only named in the title: "FIREBIRD WEST".
                    f"{venue} {title}" if "firebird" in venue.lower() else venue,
                    re.sub(r"^#\d+:\s*", "", stamp.get_text(" ", strip=True)),
                    text,
                    url=url,
                    event_id=url.rstrip("/").rsplit("/", 1)[-1],
                )
                if re.search(r"registration opens", text, re.I):
                    event.registration_status = "Upcoming"
                result.candidates.append(event)
            except (ValueError, TypeError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        return result

    async def collect(self, context: SourceContext) -> SourceResult:
        result = SourceResult(source_id=self.source_id, complete=True)
        fetched = 0
        for url in self.seed_urls(context):
            try:
                doc = await context.fetcher.fetch(
                    url, refresh=context.refresh, offline=context.offline
                )
                fetched += 1
                parsed = self.parse_document(doc)
                result.candidates.extend(parsed.candidates)
                result.reviews.extend(parsed.reviews)
                result.complete &= parsed.complete
                result.stale |= doc.stale
                result.observed_at = min(result.observed_at, doc.fetched_at)
                if not parsed.complete:
                    result.warnings.append(f"{url}: event finder layout not recognized")
            except Exception as exc:
                result.complete = False
                result.warnings.append(f"{url}: {type(exc).__name__}: {exc}")
        # A weekend shared by two regions is listed under both; keep the first.
        unique = {c.registration_url: c for c in reversed(result.candidates)}
        result.candidates = [
            c
            for c in reversed(list(unique.values()))
            if (c.end_date or c.start_date) >= context.today.isoformat()
        ]
        result.recognized_empty = result.complete and fetched > 0 and not result.candidates
        return result
