from urllib.parse import parse_qs, urljoin, urlsplit
import re
from decimal import Decimal

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from .base import Source, make_candidate, rejected
from ..models import Evidence
from ..facts.prices import MoneyObservation
from ..facts.models import FactEvidence


class SpeedVentures(Source):
    source_id = "speed_ventures"
    organizer = "Speed Ventures"
    start_url = "https://www.speedventures.com/events/Default.aspx"
    allowed_hosts = {"www.speedventures.com", "speedventures.com"}

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        cards = soup.select('a.absolutelink[href*="Detail.aspx"]')
        result = ExtractionResult(complete=bool(cards))
        if not cards:
            fields = {}
            for p in soup.select("p"):
                label = p.select_one("span.font-weight-bold")
                if label:
                    key = label.get_text(strip=True).rstrip(":").lower()
                    fields[key] = p.get_text(" ", strip=True).split(":", 1)[-1].strip()
            if fields.get("date") or fields.get("dates"):
                try:
                    detail_title = fields.get("track", "")
                    # Page description precedes the structured facts; avoid generic FAQs/footer.
                    text = soup.get_text(" ", strip=True).split("Event Information:", 1)[0]
                    event = make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        detail_title,
                        detail_title,
                        fields.get("dates") or fields["date"],
                        text,
                        url=doc.url,
                        event_id=parse_qs(urlsplit(doc.url).query).get("id", [None])[0],
                    )
                    event.track_config = fields.get("configuration")
                    quoted = fields.get("price", "")
                    amount = re.search(r"\$(\d+(?:\.\d{2})?)", quoted)
                    if amount:
                        event.price_usd = Decimal(amount[1])
                        event.evidence.append(
                            Evidence(field="price_usd", source_url=doc.url, quote=quoted)
                        )
                        event.money_observations.append(
                            MoneyObservation(
                                amount=event.price_usd,
                                category="driver_entry",
                                accepted=True,
                                evidence=[
                                    FactEvidence(
                                        url=doc.url,
                                        quote=quoted,
                                        content_hash=doc.digest,
                                        fetched_at=doc.fetched_at,
                                    )
                                ],
                            )
                        )
                    if event.track_config:
                        event.evidence.append(
                            Evidence(
                                field="track_config", source_url=doc.url, quote=event.track_config
                            )
                        )
                    event.authority = 3
                    result.candidates.append(event)
                    result.complete = True
                except ValueError as exc:
                    result.reviews.append(rejected(doc, str(fields), exc))
            return result
        for anchor in cards:
            card = anchor.parent
            if card is None:
                result.complete = False
                continue
            title = card.select_one("h4")
            stamp = card.select_one('span[style*="nowrap"]')
            text = card.get_text(" ", strip=True)
            try:
                if title is None or stamp is None:
                    raise ValueError("Missing title/date in event card")
                url = urljoin(doc.url, str(anchor["href"]))
                event = make_candidate(
                    doc,
                    self.source_id,
                    self.organizer,
                    title.get_text(strip=True),
                    title.get_text(strip=True),
                    stamp.get_text(strip=True),
                    text,
                    url=url,
                    event_id=parse_qs(urlsplit(url).query).get("id", [None])[0],
                )
                # Venue icon explicitly distinguishes the Big Track despite the generic heading.
                # Only the observed date/entry-price column's standalone price span.
                # Passenger/discount prose elsewhere in the card is not entry evidence.
                price_spans = stamp.parent.find_all("span", recursive=False) if stamp.parent else []
                amounts = [
                    re.fullmatch(r"\s*\$(\d+(?:\.\d{2})?)\s*", node.get_text(strip=True))
                    for node in price_spans
                    if node is not stamp
                ]
                amounts = [a for a in amounts if a is not None]
                amount = amounts[0] if len(amounts) == 1 else None
                if amount:
                    event.price_usd = Decimal(amount[1])
                    event.evidence.append(
                        Evidence(field="price_usd", source_url=doc.url, quote=amount[0])
                    )
                    event.money_observations.append(
                        MoneyObservation(
                            amount=event.price_usd,
                            category="driver_entry",
                            accepted=True,
                            evidence=[
                                FactEvidence(
                                    url=doc.url,
                                    quote=amount[0],
                                    content_hash=doc.digest,
                                    fetched_at=doc.fetched_at,
                                    source_role="listing",
                                )
                            ],
                        )
                    )
                icon = card.select_one("img[alt]")
                if icon and "Big Track" in str(icon.get("alt")):
                    event.venue = "Big Willow"
                result.candidates.append(event)
            except (ValueError, KeyError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        return result
