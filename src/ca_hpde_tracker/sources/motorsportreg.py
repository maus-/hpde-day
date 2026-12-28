import json
import re
from decimal import Decimal
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..models import Evidence
from ..venues import STATES, match_venue
from .base import Source, SourceContext, SourceResult, make_candidate, rejected


def parse_detail(doc: FetchDocument, source: str, organizer: str) -> ExtractionResult:
    soup = BeautifulSoup(doc.content, "html.parser")
    result = ExtractionResult()
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            payload = json.loads(script.get_text())
        except ValueError:
            continue
        nodes = payload if isinstance(payload, list) else payload.get("@graph", [payload])
        for obj in nodes:
            if obj.get("@type") != "Event":
                continue
            try:
                location = obj.get("location") or {}
                venue = location.get("name", "") if isinstance(location, dict) else str(location)
                description = BeautifulSoup(obj.get("description", ""), "html.parser").get_text(
                    " ", strip=True
                )
                intro = soup.get_text(" ", strip=True).split("About this event", 1)[0]
                event_type = (
                    "HPDE"
                    if re.search(r"\bHPDE\b", intro)
                    else "Open Track"
                    if re.search(r"open track|track day", intro, re.I) or source == "speed_district"
                    else ""
                )
                offers = obj.get("offers") or []
                offers = offers if isinstance(offers, list) else [offers]
                offer = offers[0] if offers else {}
                candidate = make_candidate(
                    doc,
                    source,
                    (obj.get("organizer") or {}).get("name", organizer),
                    obj["name"],
                    venue + " " + obj["name"],
                    obj["startDate"][:10] + " " + (obj.get("endDate") or obj["startDate"])[:10],
                    obj["name"] + " " + description,
                    event_type=event_type,
                    url=offer.get("url", doc.url),
                )
                candidate.authority = 3
                statuses = obj.get("eventStatus") or []
                statuses = statuses if isinstance(statuses, list) else [statuses]
                candidate.cancelled = any(str(s).endswith("EventCancelled") for s in statuses)
                usd = [
                    Decimal(str(o["price"]))
                    for o in offers
                    if o.get("priceCurrency") == "USD" and o.get("price") is not None
                ]
                if usd:
                    candidate.price_usd = min(usd)
                    candidate.price_notes = (
                        "Lowest published entry offer; confirm group/package and extras."
                    )
                    candidate.evidence.append(
                        Evidence(field="price_usd", source_url=doc.url, quote=json.dumps(offers))
                    )
                availability = {str(o.get("availability", "")).split("/")[-1] for o in offers}
                if "InStock" in availability:
                    candidate.registration_status = "Open"
                elif availability and availability <= {"SoldOut", "OutOfStock"}:
                    candidate.registration_status = "Sold Out"
                # Detail text must stop before related-event recommendations.
                text = soup.get_text(" ", strip=True)
                if "About this event" in text:
                    description = text.split("About this event", 1)[1].split(
                        "Event requirements", 1
                    )[0]
                    from .base import facts

                    for key, value in facts(
                        description,
                        candidate.start_date,
                        candidate.end_date or candidate.start_date,
                    ).items():
                        setattr(candidate, key, value)
                        candidate.evidence.append(
                            Evidence(field=key, source_url=doc.url, quote=description)
                        )
                result.candidates.append(candidate)
            except (ValueError, KeyError, TypeError) as exc:
                result.reviews.append(rejected(doc, str(obj), exc))
    result.complete = bool(result.candidates) and not result.reviews
    return result


def row_state(row: dict) -> str:
    """MSR's region is free text typed by organizers: "ca ", "NEVADA", "Texas"."""
    value = str(row.get("vchRegion") or "").strip().upper()
    return {
        "CALIFORNIA": "CA",
        "OREGON": "OR",
        "WASHINGTON": "WA",
        "NEVADA": "NV",
        "ARIZONA": "AZ",
    }.get(value, value)


def search_url(state: str, page: int) -> str:
    return "https://www.motorsportreg.com/api/calendar/events/?" + urlencode(
        dict(
            types="hpde-driver-school,open-track-day",
            country="US",
            region=state,
            page=page,
            pageSize=100,
        )
    )


def row_candidate(doc: FetchDocument, row: dict, source_id: str):
    """One search row as a candidate, or None when it is outside the covered scope."""
    if row.get("vchEventType") not in {"HPDE", "Open Track"} or row_state(row) not in STATES:
        return None
    venue = match_venue(row.get("vchTrackName", ""))
    if venue is None or venue.state != row_state(row):
        return None
    event = make_candidate(
        doc,
        source_id,
        row["vchClubName"],
        row["vchEventName"],
        row["vchTrackName"] + " " + row["vchEventName"],
        row["dteStart"][:10] + " " + row["dteEnd"][:10],
        row["vchEventName"],
        url=urljoin("https://www.motorsportreg.com", row["vchSlug"]),
        event_type=row["vchEventType"],
        event_id=row["uidEvent"],
    )
    event.cancelled = str(row.get("booCancelled")).lower() == "true"
    return event


async def state_listing(context: SourceContext, state: str) -> tuple[list, list[str], bool]:
    """Every search page for one state: (documents with rows, warnings, complete).

    Several sources read the same listing in one run, so it is kept on the run's
    shared context instead of being requested again for each of them.
    """
    listings = context.shared.setdefault("msr_listing", {})
    if state in listings:
        return listings[state]
    pages: list = []
    warnings: list[str] = []
    total, seen = None, 0
    for page in range(1, context.settings.max_pages + 1):
        try:
            doc = await context.fetcher.fetch(
                search_url(state, page), refresh=context.refresh, offline=context.offline
            )
            payload = json.loads(doc.content)
            if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
                raise ValueError("Unrecognized MotorsportReg search response")
            pages.append((doc, payload["events"]))
            total = int(payload["totalRecords"])
            seen += len(payload["events"])
            if payload.get("wasRadiusExpanded") or payload.get("wasRadiusRemoved"):
                warnings.append(f"MSR widened the {state} search; listed venues enforced")
            if seen >= total:
                break
            if not payload["events"]:
                raise ValueError("Pagination ended before reported total")
        except Exception as exc:
            warnings.append(f"MSR {state} page {page}: {type(exc).__name__}: {exc}")
            total = None
            break
    complete = total is not None and seen >= total
    if total is not None and not complete:
        warnings.append(f"MSR {state} search pagination incomplete; prior observations retained")
    listings[state] = (pages, warnings, complete)
    return listings[state]


async def with_details(context: SourceContext, source_id: str, candidates: list, result) -> list:
    """Replace search rows by their public detail page, for as many as the budget allows."""
    for i, candidate in enumerate(candidates[: context.settings.max_details]):
        try:
            doc = await context.fetcher.fetch(
                candidate.registration_url or "",
                refresh=context.refresh,
                offline=context.offline,
            )
            detail = parse_detail(doc, source_id, candidate.organizer)
            if len(detail.candidates) == 1:
                new = detail.candidates[0]
                if not new.event_type:
                    new.event_type = candidate.event_type
                    new.evidence.extend(e for e in candidate.evidence if e.field == "event_type")
                new.source_event_id = candidate.source_event_id
                # The listing names the track; a detail page may only name the facility.
                if not match_venue(new.venue):
                    new.venue = candidate.venue
                candidates[i] = new
            else:
                result.warnings.append(f"Detail not understood: {candidate.details_url}")
                result.enrichment_complete = False
            result.stale |= doc.stale
        except Exception as exc:
            result.enrichment_complete = False
            result.warnings.append(
                f"Detail unavailable: {candidate.details_url}: {type(exc).__name__}"
            )
    if len(candidates) > context.settings.max_details:
        result.enrichment_complete = False
        result.warnings.append("Detail budget reached; remaining entries use search evidence")
    return candidates


async def club_events(context: SourceContext, source, clubs: str) -> SourceResult:
    """Upcoming events an organizer has published on MotorsportReg.

    `clubs` is a pattern for the organizer's club name there. This is the
    organizer's own structured listing, so it needs no model call and does not
    change when their website is redesigned.
    """
    result = SourceResult(source_id=source.source_id, complete=True)
    found = []
    for state in STATES:
        pages, warnings, complete = await state_listing(context, state)
        result.complete &= complete
        result.warnings.extend(warnings)
        for doc, rows in pages:
            result.stale |= doc.stale
            result.observed_at = min(result.observed_at, doc.fetched_at)
            for row in rows:
                if not re.search(clubs, str(row.get("vchClubName") or ""), re.I):
                    continue
                try:
                    event = row_candidate(doc, row, source.source_id)
                except (KeyError, ValueError) as exc:
                    result.reviews.append(rejected(doc, str(row), exc))
                    continue
                if event and (event.end_date or event.start_date) >= context.today.isoformat():
                    found.append(event)
    result.candidates = await with_details(context, source.source_id, found, result)
    for candidate in result.candidates:
        candidate.organizer = source.organizer or candidate.organizer
    return result


class MotorsportReg(Source):
    source_id = "motorsportreg"
    organizer = ""
    start_url = "https://www.motorsportreg.com/calendar/"
    allowed_hosts = {
        "www.motorsportreg.com",
        "motorsportreg.com",
        "hookedondriving.motorsportreg.com",
        "speedsf.motorsportreg.com",
        "dl.motorsportreg.com",
    }

    def __init__(self, states: tuple[str, ...] = STATES, skip_clubs: str = ""):
        self.states = states
        # Clubs another connector already reads first-hand; listing them here as
        # well would show the same day twice under two registration links.
        self.skip_clubs = skip_clubs

    def search_url(self, page: int, state: str | None = None) -> str:
        return search_url(state or self.states[0], page)

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        try:
            payload = json.loads(doc.content)
        except ValueError:
            return parse_detail(doc, self.source_id, "")
        if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
            return ExtractionResult(warnings=["Unrecognized MotorsportReg search response"])
        result = ExtractionResult(complete=True)
        for row in payload["events"]:
            if row_state(row) not in self.states:
                continue
            if self.skip_clubs and re.search(
                self.skip_clubs, str(row.get("vchClubName") or ""), re.I
            ):
                continue
            try:
                event = row_candidate(doc, row, self.source_id)
                if event:
                    result.candidates.append(event)
            except (KeyError, ValueError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, str(row), exc))
        return result

    async def collect(self, context: SourceContext) -> SourceResult:
        result = SourceResult(source_id=self.source_id, complete=True)
        listed = 0
        for state in self.states:
            pages, warnings, complete = await state_listing(context, state)
            result.complete &= complete
            result.warnings.extend(warnings)
            for doc, rows in pages:
                listed += len(rows)
                parsed = self.parse_document(doc)
                result.candidates.extend(parsed.candidates)
                result.reviews.extend(parsed.reviews)
                result.complete &= parsed.complete
                result.stale |= doc.stale
                result.observed_at = min(result.observed_at, doc.fetched_at)
        result.recognized_empty = result.complete and listed == 0
        # Enrich a bounded number, preserving search results when details fail.
        upcoming = [
            c
            for c in result.candidates
            if (c.end_date or c.start_date) >= context.today.isoformat()
        ]
        # The soonest events get the detail budget, whichever state they are in.
        upcoming.sort(key=lambda c: c.start_date)
        result.candidates = await with_details(context, self.source_id, upcoming, result)
        return result
