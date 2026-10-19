import re

from bs4 import BeautifulSoup

from ..extraction.schemas import ExtractionResult
from ..fetch import FetchDocument
from ..venues import match_venue
from .base import Source, SourceContext, SourceResult, make_candidate, rejected

CHAPTERS = (
    "orange coast",
    "los angeles",
    "san diego",
    "santa barbara",
    "central coast",
    "golden gate",
    "diablo",
)


class ClubRegistration(Source):
    source_id = "clubregistration"
    organizer = ""
    start_url = "https://clubregistration.net/"
    allowed_hosts = {"clubregistration.net", "www.clubregistration.net"}

    def parse_document(self, doc: FetchDocument) -> ExtractionResult:
        soup = BeautifulSoup(doc.content, "html.parser")
        fields = {}
        for row in soup.select("tr"):
            cells = row.select("td, th")
            if len(cells) == 2:
                fields[cells[0].get_text(" ", strip=True).lower()] = cells[1].get_text(
                    " ", strip=True
                )
        organizer = fields.get("hosted by", "")
        venue = fields.get("location", "")
        result = ExtractionResult()
        if not organizer or not fields.get("event dates"):
            result.warnings.append(
                "Public event discovery unavailable/login required; configure public ClubRegistration event URLs"
            )
            return result
        if not match_venue(venue) or not (
            ("pca" in organizer.lower() and any(c in organizer.lower() for c in CHAPTERS))
            or re.search(r"porsche owners club|\bpoc\b", organizer, re.I)
        ):
            result.complete = True
            return result
        heading = soup.select_one("h1")
        title = heading.get_text(strip=True) if heading else ""
        description = fields.get("description", "")
        if not re.search(
            r"HPDE|driver.?s? (?:ed|education|clinic)|track day", title + " " + description, re.I
        ):
            result.complete = True
            return result
        try:
            result.candidates.append(
                make_candidate(
                    doc,
                    self.source_id,
                    organizer,
                    title,
                    venue,
                    fields["event dates"],
                    description,
                    url=doc.url,
                )
            )
            result.complete = True
        except ValueError as exc:
            result.reviews.append(rejected(doc, str(fields), exc))
        return result

    def seed_urls(self, context: SourceContext) -> list[str]:
        return context.settings.club_urls or [self.start_url]

    async def collect(self, context: SourceContext) -> SourceResult:
        if context.settings.club_urls:
            return await super().collect(context)
        doc = await context.fetcher.fetch(
            self.start_url, refresh=context.refresh, offline=context.offline
        )
        parsed = self.parse_document(doc)
        return SourceResult(
            source_id=self.source_id, warnings=parsed.warnings, complete=False, stale=doc.stale
        )
