from datetime import UTC, date, datetime
from typing import Any, Generic, Literal, TypeVar
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator

from ..urls import validate_public_url

T = TypeVar("T")
FactState = Literal["published", "not_stated", "conflicting", "not_processed", "unavailable"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FactScope(Contract):
    event_id: str | None = None
    organizer_id: str = ""
    group_id: str | None = None
    dates: tuple[date, ...] = ()
    package_id: str | None = None


class FactEvidence(Contract):
    url: str
    quote: str = ""
    asset_url: str | None = None
    page_number: int | None = None
    content_hash: str = ""
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    extractor_version: str = "1"
    source_role: Literal["event", "policy", "listing"] = "event"
    scope: FactScope = Field(default_factory=FactScope)

    @field_validator("url", "asset_url")
    @classmethod
    def valid_url(cls, v):
        return validate_public_url(v) if v else v


class FactObservation(Contract):
    observation_id: str = Field(default_factory=lambda: str(uuid4()))
    field: str
    value: Any = None
    scope: FactScope = Field(default_factory=FactScope)
    evidence: list[FactEvidence] = Field(default_factory=list)
    validation: Literal["pending", "accepted", "rejected", "review"] = "pending"
    validation_route: str = ""
    semantic_version: str = "1"
    policy_version: str | None = None


class FieldCheck(Contract):
    field: str
    scope: FactScope = Field(default_factory=FactScope)
    document_set: str = ""
    complete: bool = False
    checked_at: datetime | None = None
    outcome: str = "pending"
    stale: bool = False


class ResolvedFact(Contract, Generic[T]):
    state: FactState = "not_processed"
    value: T | None = None
    provenance: list[FactEvidence] = Field(default_factory=list)
    reason: str = "pending"
    checked_at: datetime | None = None
    stale: bool = False
    competing: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def only_published_value(self):
        if self.state != "published" and self.value is not None:
            raise ValueError("Only published facts expose values")
        return self


class ResolvedEventFacts(Contract):
    version: int = 1
    fields: dict[str, ResolvedFact] = Field(default_factory=dict)
    groups: list[dict[str, Any]] = Field(default_factory=list)
    documents: dict[str, str] = Field(default_factory=dict)
    context: str = ""
    policy_links: list[str] = Field(default_factory=list)
