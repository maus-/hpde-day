import json
import re
from decimal import Decimal
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..models import Evidence, CandidateEvent
from ..venues import match_venue
from .base import Source, make_candidate, rejected


class SoCalDriversClub(Source):
    source_id = "socal_drivers_club"
    organizer = "SoCal Drivers Club"
    start_url = "https://www.socaldriversclub.com/events"
    allowed_hosts = {
        "www.socaldriversclub.com",
        "socaldriversclub.com",
        "images.squarespace-cdn.com",
        "static1.squarespace.com",
    }

    def seed_urls(self, context):
        return [self.start_url, "https://www.socaldriversclub.com/event-registration"]

    async def collect(self, context):
        result = await super().collect(context)
        unique: dict[tuple, CandidateEvent] = {}
        for candidate in result.candidates:
            key = (
                (
                    candidate.registration_url,
                    candidate.start_date,
                    candidate.end_date,
                    candidate.venue,
                )
                if candidate.registration_url is None
                else (candidate.registration_url, candidate.start_date, candidate.end_date)
            )
            previous = unique.get(key)
            if previous is None or (candidate.authority, len(candidate.evidence)) > (
                previous.authority,
                len(previous.evidence),
            ):
                unique[key] = candidate
        result.candidates = list(unique.values())
        return result

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        result = ExtractionResult()
        product = soup.select_one("h1.product-title")
        if product:
            description = soup.select_one(".product-description")
            text = description.get_text(" ", strip=True) if description else ""
            title = product.get_text(strip=True)
            try:
                event = make_candidate(
                    doc,
                    self.source_id,
                    self.organizer,
                    title,
                    title,
                    title,
                    text,
                    url=doc.url,
                    event_type="Open Track",
                )
                for script in soup.select('script[type="application/ld+json"]'):
                    obj = json.loads(script.get_text())
                    if obj.get("@type") == "Product":
                        offer = obj.get("offers", {})
                        if (
                            offer.get("priceCurrency") == "USD"
                            and offer.get("lowPrice") is not None
                        ):
                            event.price_usd = Decimal(str(offer["lowPrice"]))
                            event.price_notes = (
                                "Lowest advertised registration option; confirm run group/package."
                            )
                            event.evidence.append(
                                Evidence(
                                    field="price_usd", source_url=doc.url, quote=json.dumps(offer)
                                )
                            )
                        if offer.get("availability", "").endswith("InStock"):
                            event.registration_status = "Open"
                        elif offer.get("availability", "").endswith("OutOfStock"):
                            event.registration_status = "Sold Out"
                result.candidates.append(event)
                result.complete = True
            except (ValueError, KeyError) as exc:
                result.reviews.append(rejected(doc, title, exc))
            return result
        # The store catalog contains event links omitted from the calendar text.
        for anchor in soup.select('a[href*="/event-registration/p/"]'):
            text = anchor.get_text(" ", strip=True)
            if not match_venue(text) or not re.search(r"\d{1,2}/\d{1,2}/\d{2,4}", text):
                continue
            if re.search(r"garage|rental|coaching|transport|merch|gift", text, re.I):
                continue
            try:
                result.candidates.append(
                    make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        text[:200],
                        text,
                        text,
                        text,
                        url=urljoin(doc.url, str(anchor["href"])),
                        event_type="Open Track",
                    )
                )
            except ValueError:
                continue
        # Segment the long text block at actual dated headings, not each run-group line.
        for block in soup.select(".sqs-html-content"):
            sections: list[list[Tag]] = []
            for child in block.children:
                if not isinstance(child, Tag):
                    continue
                if child.name in {"h2", "h3", "h4"} and re.search(
                    r"\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2}", child.get_text()
                ):
                    sections.append([child])
                elif sections:
                    sections[-1].append(child)
            for section in sections:
                text = " ".join(node.get_text(" ", strip=True) for node in section)
                if not match_venue(text):
                    continue
                link = next(
                    (
                        a
                        for node in section
                        for a in node.select('a[href*="/event-registration/p/"]')
                    ),
                    None,
                )
                try:
                    result.candidates.append(
                        make_candidate(
                            doc,
                            self.source_id,
                            self.organizer,
                            text[:200],
                            text,
                            section[0].get_text(strip=True),
                            text,
                            url=urljoin(doc.url, str(link["href"])) if link else None,
                            event_type="Open Track",
                        )
                    )
                except ValueError as exc:
                    result.reviews.append(rejected(doc, text, exc))
        result.complete = bool(result.candidates) and not result.reviews
        return result
