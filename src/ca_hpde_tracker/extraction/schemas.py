from datetime import date, datetime

from pydantic import Field

from ..models import CandidateEvent, Model, ReviewItem


class ExtractionContext(Model):
    source_id: str
    document_url: str
    observed_date: date
    published_year: int | None = None


class ImagePart(Model):
    data_url: str
    locator: str
    page_number: int | None = None
    width: int
    height: int


class PreparedDocument(Model):
    text: str
    images: list[ImagePart] = Field(default_factory=list)
    digest: str
    fetched_at: datetime
    truncated: bool = False


class ExtractionPayload(Model):
    events: list[CandidateEvent]


class ExtractionResult(Model):
    candidates: list[CandidateEvent] = Field(default_factory=list)
    reviews: list[ReviewItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    complete: bool = False
