import json
import re
from decimal import Decimal
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..models import Evidence
from ..venues import match_venue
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

    def search_url(self, page: int) -> str:
        return "https://www.motorsportreg.com/api/calendar/events/?" + urlencode(
            dict(
                lat=33.565,
                lng=-117.727,
                radius=500,
                types="hpde-driver-school,open-track-day",
                country="US",
                region="CA",
                page=page,
                pageSize=100,
            )
        )

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        try:
            payload = json.loads(doc.content)
        except ValueError:
            return parse_detail(doc, self.source_id, "")
        if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
            return ExtractionResult(warnings=["Unrecognized MotorsportReg search response"])
        result = ExtractionResult(complete=True)
        for row in payload["events"]:
            if (
                row.get("vchEventType") not in {"HPDE", "Open Track"}
                or row.get("vchRegion") != "CA"
            ):
                continue
            if not match_venue(row.get("vchTrackName", "")):
                continue
            try:
                event = make_candidate(
                    doc,
                    self.source_id,
                    row["vchClubName"],
                    row["vchEventName"],
                    row["vchTrackName"] + " " + row["vchEventName"],
                    row["dteStart"][:10] + " " + row["dteEnd"][:10],
                    row["vchEventName"],
                    url=urljoin("https://www.motorsportreg.com", row["vchSlug"]),
                    event_type=row["vchEventType"],
                    event_id=row["uidEvent"],
                )
                event.cancelled = bool(row.get("booCancelled"))
                result.candidates.append(event)
            except (KeyError, ValueError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, str(row), exc))
        return result

    async def collect(self, context: SourceContext) -> SourceResult:
        result = SourceResult(source_id=self.source_id, complete=True)
        total, seen = None, 0
        for page in range(1, context.settings.max_pages + 1):
            try:
                doc = await context.fetcher.fetch(
                    self.search_url(page), refresh=context.refresh, offline=context.offline
                )
                payload = json.loads(doc.content)
                parsed = self.parse_document(doc)
                result.candidates.extend(parsed.candidates)
                result.reviews.extend(parsed.reviews)
                result.complete &= parsed.complete
                result.stale |= doc.stale
                result.observed_at = min(result.observed_at, doc.fetched_at)
                total = int(payload["totalRecords"])
                seen += len(payload["events"])
                if payload.get("wasRadiusExpanded") or payload.get("wasRadiusRemoved"):
                    result.warnings.append(
                        "MSR expanded geographic radius; canonical California venues enforced"
                    )
                if seen >= total:
                    result.recognized_empty = total == 0
                    break
                if not payload["events"]:
                    raise ValueError("Pagination ended before reported total")
            except Exception as exc:
                result.complete = False
                result.warnings.append(f"MSR page {page}: {type(exc).__name__}: {exc}")
                break
        if total is not None and seen < total:
            result.complete = False
            result.warnings.append("Search pagination incomplete; prior observations retained")
        # Enrich a bounded number, preserving search results when details fail.
        upcoming = [
            c
            for c in result.candidates
            if (c.end_date or c.start_date) >= context.today.isoformat()
        ]
        result.candidates = upcoming
        for i, candidate in enumerate(upcoming[: context.settings.max_details]):
            try:
                doc = await context.fetcher.fetch(
                    candidate.registration_url or "",
                    refresh=context.refresh,
                    offline=context.offline,
                )
                detail = parse_detail(doc, self.source_id, candidate.organizer)
                if len(detail.candidates) == 1:
                    new = detail.candidates[0]
                    if not new.event_type:
                        new.event_type = candidate.event_type
                        new.evidence.extend(
                            e for e in candidate.evidence if e.field == "event_type"
                        )
                    new.source_event_id = candidate.source_event_id
                    result.candidates[i] = new
                else:
                    result.warnings.append(f"Detail not understood: {candidate.details_url}")
                    result.enrichment_complete = False
                result.stale |= doc.stale
            except Exception as exc:
                result.enrichment_complete = False
                result.warnings.append(
                    f"Detail unavailable: {candidate.details_url}: {type(exc).__name__}"
                )
        if len(upcoming) > context.settings.max_details:
            result.enrichment_complete = False
            result.warnings.append("Detail budget reached; remaining entries use search evidence")
        return result
