import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from .base import Source, make_candidate, rejected


class SpeedSF(Source):
    source_id = "speedsf"
    organizer = "SpeedSF"
    start_url = "https://www.speedsf.com/"
    allowed_hosts = {
        "www.speedsf.com",
        "speedsf.com",
        "www.motorsportreg.com",
        "speedsf.motorsportreg.com",
        "images.squarespace-cdn.com",
        "msreg.com",
    }

    # SpeedSF registers every event on MotorsportReg, with full dates. Its own
    # schedule page prints "Jun 6–7" under month headings and no year.
    msr_clubs = r"^speed\s*sf"

    async def collect(self, context):
        from .motorsportreg import club_events

        listed = await club_events(context, self, self.msr_clubs)
        listed.candidates = [c for c in listed.candidates if "slip happens" not in c.title.lower()]
        if listed.candidates:
            for candidate in listed.candidates:
                candidate.official_source_url = "https://www.speedsf.com/events"
            return listed
        # Discover the currently advertised year; never hard-code 2026 forever.
        doc = await context.fetcher.fetch(
            self.start_url, refresh=context.refresh, offline=context.offline
        )
        soup = BeautifulSoup(doc.content, "html.parser")
        links = sorted(
            {
                urljoin(doc.url, str(link["href"]))
                for link in soup.select('a[href^="/events20"]')
                if re.search(r"/events(20\d{2})(?:/|$)", str(link["href"]))
            }
        )
        current = [
            url
            for url in links
            if (year_match := re.search(r"events(20\d{2})", url))
            and int(year_match[1]) >= context.today.year
        ]
        self._schedule_urls = (current or links or [self.start_url])[: context.settings.max_pages]
        result = await super().collect(context)
        result.warnings = listed.warnings + result.warnings
        if len(current or links) > context.settings.max_pages:
            result.complete = False
            result.warnings.append("Season discovery exceeded page budget")
        return result

    def seed_urls(self, context):
        return getattr(self, "_schedule_urls", [self.start_url])

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        title = soup.title.get_text() if soup.title else ""
        year = re.search(r"\b(20\d{2})\b", title)
        cards = soup.select(".ssf-card")
        result = ExtractionResult(complete=bool(cards) and bool(year))
        for card in cards:
            text = card.get_text(" ", strip=True)
            if "HPDE" not in text or "Slip Happens" in text:
                continue
            name = card.select_one(".ssf-card-title")
            stamp = card.select_one(".ssf-card-date")
            link = card.select_one(".ssf-reg-btn[href]")
            try:
                if not name or not stamp or not year:
                    raise ValueError("Missing date/title or authoritative schedule year")
                result.candidates.append(
                    make_candidate(
                        doc,
                        self.source_id,
                        self.organizer,
                        name.get_text(strip=True),
                        name.get_text(strip=True),
                        stamp.get_text(strip=True),
                        text,
                        url=urljoin(doc.url, str(link["href"])) if link else None,
                        year=int(year[1]),
                    )
                )
            except ValueError as exc:
                result.complete = False
                result.reviews.append(rejected(doc, text, exc))
        return result
