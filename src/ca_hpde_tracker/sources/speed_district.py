import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from .base import Source, make_candidate, rejected


class SpeedDistrict(Source):
    source_id = "speed_district"
    organizer = "Speed District"
    start_url = "https://speeddistrict.com/events/"
    allowed_hosts = {"speeddistrict.com", "www.speeddistrict.com"}

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        cards = soup.select(".sd-event-card")
        result = ExtractionResult(complete=bool(cards))
        for card in cards:
            title = card.select_one(".sd-event-card__title")
            stamp = card.select_one(".sd-event-card__date")
            # The event path has been /eventz/ and /events/<slug>/; the card's own
            # title link is the registration page whichever it is.
            link = (
                card.select_one(".sd-event-card__title a[href]")
                or card.select_one('a[href*="/eventz/"]')
                or card.select_one("a.sd-btn[href]")
            )
            text = card.get_text(" ", strip=True)
            try:
                if not title or not stamp or not link:
                    raise ValueError("Event card missing required fields")
                result.candidates.append(
                    make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        title.get_text(strip=True),
                        title.get_text(strip=True),
                        stamp.get_text(strip=True),
                        text,
                        url=urljoin(doc.url, str(link["href"])),
                        event_type="Open Track",
                    )
                )
            except ValueError as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        # Annual table fallback, year from its explicit heading (not copyright).
        heading = soup.find(string=re.compile(r"20\d{2} Season Schedule"))
        if not cards and heading:
            year_match = re.search(r"20\d{2}", str(heading))
            assert year_match is not None
            year = int(year_match[0])
            for row in soup.select("table tr"):
                cells = row.select("td")
                if len(cells) < 3:
                    continue
                try:
                    result.candidates.append(
                        make_candidate(
                            doc,
                            self.source_id,
                            self.organizer,
                            cells[2].get_text(strip=True),
                            cells[2].get_text(strip=True),
                            cells[0].get_text(strip=True),
                            row.get_text(" ", strip=True),
                            year=year,
                            event_type="Open Track",
                        )
                    )
                except ValueError as exc:
                    result.reviews.append(rejected(doc, row.get_text(), exc))
            result.complete = bool(result.candidates) and not result.reviews
        return result
