"""Validated public contracts. Unknown is intentionally different from False."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import uuid4
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .urls import validate_public_url
from .facts.models import ResolvedEventFacts
from .facts.prices import MoneyObservation

Region = Literal["SoCal", "NorCal", "Northwest", "Southwest"]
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
    official_source_url: str | None = None
    money_observations: list[MoneyObservation] = Field(default_factory=list)
    title: str
    organizer: str
    track_config: str | None = None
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

    @model_validator(mode="before")
    @classmethod
    def read_legacy_records(cls, data: Any) -> Any:
        if isinstance(data, dict):
            legacy = {"novice_friendly", "instruction_available", "novice_details"}
            data = {k: v for k, v in data.items() if k not in legacy}
            data["evidence"] = [
                e
                for e in data.get("evidence", [])
                if (e.get("field") if isinstance(e, dict) else e.field) not in legacy
            ]
        return data

    @field_validator("registration_url", "details_url", "official_source_url")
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


PointBy = Literal["required", "not_required", "unknown"]
PassingZones = Literal["straights", "designated", "anywhere", "unknown"]
RequirementKind = Literal[
    "no_prior_experience",
    "prior_experience",
    "minimum_track_days",
    "solo_signoff",
    "instructor",
    "organizer_approval",
]


class DriverRequirement(Model):
    kind: RequirementKind
    text: str = Field(min_length=1, max_length=600)
    minimum_track_days: int | None = Field(default=None, ge=0)
    comparator: str = "gte"
    condition: str = ""


class DrivingGroup(Model):
    name: str = Field(min_length=1, max_length=160)
    scope: Literal["event", "group"] = "group"
    point_by: PointBy = "unknown"
    passing_zones: PassingZones = "unknown"
    requirements: list[DriverRequirement] = Field(default_factory=list, max_length=14)
    coaching: str = ""
    availability: str = ""
    applies_on: list[date] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class RulesReport(Model):
    schema_version: str = ""
    policy_key: str = ""
    retryable: bool = False
    status: Literal["unverified", "verified", "partial", "not_found"] = "unverified"
    groups: list[DrivingGroup] = Field(default_factory=list)
    checked_at: datetime | None = None
    event_fingerprint: str = ""
    documents: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    verification: str = ""
    decision_answers: list[dict[str, Any]] = Field(default_factory=list)
    held_groups: list[DrivingGroup] = Field(default_factory=list)


class Event(EventFacts):
    record_source_hashes: dict[str, str] = Field(default_factory=dict)
    record_preserved: bool = False
    details_summary: str = ""
    useful_details: list[str] = Field(default_factory=list)
    entry_options: list[dict[str, Any]] = Field(default_factory=list)
    facts: ResolvedEventFacts = Field(default_factory=ResolvedEventFacts)
    rules: RulesReport = Field(default_factory=RulesReport)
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
        if re.search(r"\bcancel(?:led|ed)\b", self.title, re.I):
            self.cancelled = True
        if self.end_date < self.start_date:
            raise ValueError("End date precedes start date")
        if (self.end_date - self.start_date).days > 31:
            raise ValueError("Event range exceeds 31 days; review the source")
        return self

    @property
    def day_label(self) -> str:
        start = self.start_date.strftime("%a")
        return start if self.start_date == self.end_date else f"{start}–{self.end_date:%a}"


class ReviewItem(Model):
    source_url: str
    reason: str
    explanation: str
    candidate: dict[str, Any] = Field(default_factory=dict)


# Health state of a source that was read in full and lists nothing upcoming.
EMPTY_STATE = "no events posted"


class SourceHealth(Model):
    source_id: str
    state: str = "unknown"
    last_attempt: datetime | None = None
    last_success: datetime | None = None
    count: int = 0
    stale: bool = False
    warnings: list[str] = Field(default_factory=list)


class ScheduleSnapshot(Model):
    coverage: dict[str, Any] = Field(default_factory=dict)
    events: list[Event] = Field(default_factory=list)
    health: list[SourceHealth] = Field(default_factory=list)
    reviews: list[ReviewItem] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=utcnow)
    usable: bool = False
    ai_usage: dict[str, Any] = Field(default_factory=dict)
