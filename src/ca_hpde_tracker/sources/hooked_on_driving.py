from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..venues import match_venue
from .base import Source, make_candidate, rejected


class HookedOnDriving(Source):
    source_id = "hooked_on_driving"
    organizer = "Hooked On Driving"
    start_url = "https://www.hookedondriving.com/track-days-schedule/california/"
    allowed_hosts = {
        "www.hookedondriving.com",
        "hookedondriving.com",
        "hookedondriving.motorsportreg.com",
        "www.motorsportreg.com",
    }

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        cards = soup.select(".hod-event")
        result = ExtractionResult(complete=bool(cards))
        for card in cards:
            title = card.select_one(".hod-event__name")
            venue = card.select_one(".hod-event__venue")
            stamp = card.select_one(".hod-event__full-date")
            counter = card.select_one("[data-end-date]")
            link = card.select_one("a.hod-event__link")
            text = card.get_text(" ", strip=True)
            try:
                if (
                    title is None
                    or venue is None
                    or stamp is None
                    or counter is None
                    or link is None
                ):
                    raise ValueError("Missing event date/year or venue")
                venue_text = venue.get_text(strip=True) + " " + title.get_text(strip=True)
                if not match_venue(venue_text):
                    continue
                result.candidates.append(
                    make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        title.get_text(strip=True),
                        venue_text,
                        stamp.get_text(strip=True),
                        text,
                        url=str(link["href"]),
                        year=int(str(counter["data-end-date"])[:4]),
                    )
                )
            except (ValueError, TypeError) as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        return result
