from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from .base import Source, make_candidate, rejected


class SpeedVentures(Source):
    source_id = "speed_ventures"
    organizer = "Speed Ventures"
    start_url = "https://www.speedventures.com/events/Default.aspx"
    allowed_hosts = {"www.speedventures.com", "speedventures.com"}

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        cards = soup.select('a.absolutelink[href*="Detail.aspx"]')
        result = ExtractionResult(complete=bool(cards))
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
                icon = card.select_one("img[alt]")
                if icon and "Big Track" in str(icon.get("alt")):
                    event.venue = "Big Willow"
                result.candidates.append(event)
            except (ValueError, KeyError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        return result
