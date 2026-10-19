"""Validated public contracts. Unknown is intentionally different from False."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from .urls import validate_public_url

Region = Literal["SoCal", "NorCal"]
Status = Literal["Open", "Waitlist", "Sold Out", "Upcoming", "Unknown"]


def utcnow() -> datetime:
    return datetime.now(UTC)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(Model):
    field: str
    source_url: str
    quote: str | None = None
    asset_url: str | None = None
    page_number: int | None = Field(default=None, ge=1)

    @field_validator("source_url", "asset_url")
    @classmethod
    def url_valid(cls, value: str | None) -> str | None:
        return validate_public_url(value) if value else None


class EventFacts(Model):
    title: str
    organizer: str
    track_config: str | None = None
    novice_friendly: bool | None = None
    instruction_available: bool | None = None
    novice_details: str = ""
    group_availability: str = ""
    sound_limit_db: int | None = Field(default=None, ge=50, le=150)
    price_usd: Decimal | None = Field(default=None, ge=0)
    price_notes: str = ""
    registration_status: Status = "Unknown"
    registration_url: str | None = None
    details_url: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    cancelled: bool = False
    notes: str = ""
    observed_at: datetime = Field(default_factory=utcnow)

    @field_validator("registration_url", "details_url")
    @classmethod
    def url_valid(cls, value: str | None) -> str | None:
        return validate_public_url(value) if value else None


class CandidateEvent(EventFacts):
    source_id: str
    source_event_id: str | None = None
    start_date: str
    end_date: str | None = None
    venue: str
    event_type: str = ""
    authority: int = Field(default=1, ge=0, le=3)


class Event(EventFacts):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    start_date: date
    end_date: date
    track_canonical: str
    layout_id: str | None = None
    region: Region
    porsche_specific: bool = False
    observation_keys: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    stale: bool = False
    unconfirmed: bool = False
    authority: int = 1

    @model_validator(mode="after")
    def dates_ordered(self) -> "Event":
        if self.end_date < self.start_date:
            raise ValueError("End date precedes start date")
        if (self.end_date - self.start_date).days > 31:
            raise ValueError("Event range exceeds 31 days; review the source")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def day_label(self) -> str:
        start = self.start_date.strftime("%a")
        return start if self.start_date == self.end_date else f"{start}–{self.end_date:%a}"


class ReviewItem(Model):
    source_url: str
    reason: str
    explanation: str
    candidate: dict[str, Any] = Field(default_factory=dict)


class SourceHealth(Model):
    source_id: str
    state: str = "unknown"
    last_attempt: datetime | None = None
    last_success: datetime | None = None
    count: int = 0
    stale: bool = False
    warnings: list[str] = Field(default_factory=list)


class ScheduleSnapshot(Model):
    events: list[Event] = Field(default_factory=list)
    health: list[SourceHealth] = Field(default_factory=list)
    reviews: list[ReviewItem] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=utcnow)
    usable: bool = False
