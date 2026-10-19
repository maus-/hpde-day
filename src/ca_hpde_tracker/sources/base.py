import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from dateutil.parser import parse
from pydantic import Field

from ..config import Settings
from ..extraction.documents import prepare_document
from ..extraction.openai import Extractor
from ..extraction.schemas import ExtractionContext, ExtractionResult
from ..fetch import FetchDocument, Fetcher
from ..models import CandidateEvent, Evidence, ReviewItem, utcnow
from ..venues import match_venue

MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"


def parse_dates(text: str, year: int | None = None) -> tuple[str, str]:
    text = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text, flags=re.I)
    iso = re.findall(r"\b20\d{2}-\d{2}-\d{2}\b", text)
    if iso:
        return date.fromisoformat(iso[0]).isoformat(), date.fromisoformat(iso[-1]).isoformat()
    numeric = re.findall(r"\b\d{1,2}/\d{1,2}/(?:20)?\d{2}\b", text)
    if numeric:
        dates = [parse(x, dayfirst=False).date().isoformat() for x in numeric]
        return dates[0], dates[-1]
    explicit = re.findall(rf"\b({MONTH}\s+\d{{1,2}},?\s+20\d{{2}})\b", text, re.I)
    if len(explicit) >= 2:
        return parse(explicit[0]).date().isoformat(), parse(explicit[-1]).date().isoformat()
    found_year = re.search(r"\b(20\d{2})\b", text)
    if found_year:
        year = int(found_year[1])
    if year is None:
        raise ValueError("Missing explicit event year")
    match = re.search(
        rf"({MONTH})\s+(\d{{1,2}})(?:\s*[-–—&]\s*(?:({MONTH})\s+)?(\d{{1,2}}))?", text, re.I
    )
    if not match:
        raise ValueError("Unrecognized event date")
    first = parse(f"{match[1]} {match[2]} {year}").date()
    last = parse(f"{match[3] or match[1]} {match[4] or match[2]} {year}").date()
    if last < first:
        raise ValueError("Ambiguous cross-year date range")
    return first.isoformat(), last.isoformat()


def facts(text: str, start: str, end: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    sound = set(re.findall(r"\b(\d{2,3})\s*d[bB]\b", text, re.I))
    if len(sound) == 1:
        result["sound_limit_db"] = int(next(iter(sound)))
    elif len(sound) > 1:
        result["notes"] = "Conflicting sound limits; consult event details."
    price = re.search(r"\$\s*(\d[\d,]*(?:\.\d{2})?)", text)
    if price:
        result["price_usd"] = Decimal(price[1].replace(",", ""))
        result["price_notes"] = (
            "Published starting/base price; confirm package and mandatory extras."
        )
    novice = re.search(r"novice|beginner|first[- ]time|all experience levels", text, re.I)
    coaching = re.search(
        r"coaching|classroom (?:instruction|sessions)|in[- ]car instruction|lead[- ]follow|instructor (?:included|provided|assigned)",
        text,
        re.I,
    )
    if re.search(
        r"experienced drivers (?:only|looking)|no (?:novices|beginners)|solo only|advanced only",
        text,
        re.I,
    ):
        result["novice_friendly"] = False
    elif novice:
        result["novice_friendly"] = True
    if novice and coaching and result.get("novice_friendly") is not False:
        result["instruction_available"] = True
        result["novice_details"] = text[
            max(0, min(novice.start(), coaching.start()) - 30) : max(novice.end(), coaching.end())
            + 160
        ]
        # A day-specific promise must cover the entire registration range.
        days = re.findall(
            r"\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+(?:features|offers)",
            text,
            re.I,
        )
        if days and (
            start != end
            or date.fromisoformat(start).strftime("%A").lower() not in [d.lower() for d in days]
        ):
            result["instruction_available"] = None
            result["notes"] = (
                "Day-specific coaching conflict or partial-day coverage; verify with organizer."
            )
    if re.search(
        r"no (?:instruction|coaching)|instruction (?:not offered|unavailable)", text, re.I
    ):
        result["instruction_available"] = False
    group = re.search(
        r"(?:novice|beginner|first[- ]time)[^.\n]{0,70}(?:sold out|waitlist)", text, re.I
    )
    if group:
        result["group_availability"] = group[0]
    if not group and re.search(r"\b(?:sold out|\$old out)\b", text, re.I):
        result["registration_status"] = "Sold Out"
    elif not group and re.search(r"join (?:the )?wait\s*list", text, re.I):
        result["registration_status"] = "Waitlist"
    elif re.search(r"registration (?:is )?(?:now )?open\b|only \d+ left in stock", text, re.I):
        result["registration_status"] = "Open"
    return result


def make_candidate(
    doc: FetchDocument,
    source: str,
    organizer: str,
    title: str,
    venue: str,
    date_text: str,
    text: str,
    *,
    url: str | None = None,
    year: int | None = None,
    event_type: str = "HPDE",
    event_id: str | None = None,
) -> CandidateEvent:
    start, end = parse_dates(date_text, year)
    extracted = facts(text, start, end)
    evidence = [
        Evidence(field=field, source_url=doc.url, quote=quote)
        for field, quote in [
            ("start_date", date_text),
            ("end_date", date_text),
            ("venue", venue),
            ("event_type", event_type),
        ]
        + [(field, text) for field in extracted]
    ]
    return CandidateEvent(
        source_id=source,
        source_event_id=event_id,
        title=title,
        organizer=organizer,
        venue=venue,
        start_date=start,
        end_date=end,
        event_type=event_type,
        details_url=url or doc.url,
        registration_url=url,
        evidence=evidence,
        observed_at=doc.fetched_at,
        **extracted,
    )


class SourceResult(ExtractionResult):
    source_id: str
    enrichment_complete: bool = True
    recognized_empty: bool = False
    observed_at: datetime = Field(default_factory=utcnow)
    stale: bool = False


@dataclass
class SourceContext:
    fetcher: Fetcher
    extractor: Extractor
    settings: Settings
    today: date
    refresh: bool = False
    offline: bool = False


class Source:
    source_id = ""
    organizer = ""
    start_url = ""
    allowed_hosts: set[str] = set()

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        raise NotImplementedError

    def seed_urls(self, context: SourceContext) -> list[str]:
        return [self.start_url]

    async def parse_or_extract(
        self, doc: FetchDocument, context: SourceContext
    ) -> ExtractionResult:
        result = self.parse_document(doc)
        if not result.complete and not result.candidates:
            ctx = ExtractionContext(
                source_id=self.source_id, document_url=doc.url, observed_date=context.today
            )
            extracted = await context.extractor.extract(
                prepare_document(doc, ctx), ctx, offline=context.offline
            )
            result.candidates.extend(extracted.candidates)
            result.reviews.extend(extracted.reviews)
            result.warnings.extend(extracted.warnings)
            result.complete = extracted.complete
        return result

    async def collect(self, context: SourceContext) -> SourceResult:
        result = SourceResult(source_id=self.source_id, complete=True)
        documents = []
        for url in self.seed_urls(context):
            try:
                doc = await context.fetcher.fetch(
                    url, refresh=context.refresh, offline=context.offline
                )
                documents.append(doc)
                parsed = await self.parse_or_extract(doc, context)
                result.candidates.extend(parsed.candidates)
                result.reviews.extend(parsed.reviews)
                result.warnings.extend(parsed.warnings)
                result.complete &= parsed.complete
                result.stale |= doc.stale
            except Exception as exc:
                result.complete = False
                result.warnings.append(f"{url}: {type(exc).__name__}: {exc}")
        # Only candidate-linked event pages, not arbitrary crawler navigation.
        future = [
            c
            for c in result.candidates
            if (c.end_date or c.start_date) >= context.today.isoformat()
        ]
        result.candidates = future
        if documents:
            result.observed_at = min(doc.fetched_at for doc in documents)
        visited = {d.url for d in documents}
        count = 0
        for index, candidate in enumerate(list(result.candidates)):
            url = candidate.registration_url or ""
            if not url or url in visited:
                continue
            if count >= context.settings.max_details:
                result.enrichment_complete = False
                result.warnings.append("Detail-page budget reached; some fields remain unknown")
                break
            visited.add(url)
            count += 1
            try:
                doc = await context.fetcher.fetch(
                    url, refresh=context.refresh, offline=context.offline
                )
                from .motorsportreg import parse_detail

                detail = parse_detail(doc, self.source_id, self.organizer)
                if not detail.candidates:
                    detail = await self.parse_or_extract(doc, context)
                result.enrichment_complete &= detail.complete
                matching = [
                    c
                    for c in detail.candidates
                    if c.start_date == candidate.start_date and match_venue(c.venue)
                ]
                if len(matching) == 1:
                    new = matching[0]
                    listed_venue = match_venue(candidate.venue, candidate.track_config)
                    detailed_venue = match_venue(new.venue, new.track_config)
                    values = new.model_dump(
                        exclude={
                            "source_id",
                            "source_event_id",
                            "organizer",
                            "start_date",
                            "end_date",
                            "evidence",
                            "observed_at",
                        }
                    )
                    updates = {
                        k: v
                        for k, v in values.items()
                        if v is not None and v != "" and v != "Unknown" and v != []
                    }
                    updates["evidence"] = candidate.evidence + new.evidence
                    if (
                        listed_venue
                        and listed_venue.layout_id
                        and detailed_venue
                        and not detailed_venue.layout_id
                    ):
                        updates["venue"] = candidate.venue
                    updates["authority"] = 3
                    updates["observed_at"] = min(candidate.observed_at, new.observed_at)
                    result.candidates[index] = candidate.model_copy(update=updates)
                result.reviews.extend(detail.reviews)
                result.warnings.extend(detail.warnings)
                result.stale |= doc.stale
            except Exception as exc:
                result.enrichment_complete = False
                result.warnings.append(f"Detail unavailable: {url}: {type(exc).__name__}")
        # Calendar assets only; do not send unrelated photography to the model.
        for doc in documents:
            soup = BeautifulSoup(doc.content, "html.parser")
            for node in soup.select("a[href], img[src], img[data-src]"):
                address = str(node.get("href") or node.get("data-src") or node.get("src") or "")
                descriptor = f"{address} {node.get('alt', '')} {node.get_text(' ', strip=True)}"
                if not re.search(r"schedule|calendar|flyer", descriptor, re.I) or not re.search(
                    r"\.(pdf|png|jpg|jpeg)(?:\?|$)", address, re.I
                ):
                    continue
                url = urljoin(doc.url, address)
                if url in visited or urlsplit(url).hostname not in self.allowed_hosts:
                    continue
                if count >= context.settings.max_details:
                    result.complete = False
                    break
                visited.add(url)
                count += 1
                try:
                    asset = await context.fetcher.fetch(
                        url, refresh=context.refresh, offline=context.offline
                    )
                    ctx = ExtractionContext(
                        source_id=self.source_id, document_url=url, observed_date=context.today
                    )
                    parsed = await context.extractor.extract(
                        prepare_document(asset, ctx), ctx, offline=context.offline
                    )
                    result.candidates.extend(parsed.candidates)
                    result.reviews.extend(parsed.reviews)
                    result.warnings.extend(parsed.warnings)
                    result.complete &= parsed.complete
                except Exception as exc:
                    result.complete = False
                    result.warnings.append(f"Calendar asset unavailable: {type(exc).__name__}")
        if result.complete and documents and not result.candidates:
            result.recognized_empty = True
        if not result.candidates and not result.recognized_empty:
            result.complete = False
            result.warnings.append(
                "No verified upcoming events; not an authoritative empty schedule"
            )
        return result


def rejected(doc: FetchDocument, text: str, exc: Exception) -> ReviewItem:
    return ReviewItem(
        source_url=doc.url,
        reason="ambiguous_source",
        explanation=str(exc),
        candidate={"text": text[:3000]},
    )
