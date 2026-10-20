import hashlib
from datetime import UTC, datetime
from typing import Any, Literal
from pydantic import Field
from ..models import Model


class JobSpec(Model):
    kind: Literal[
        "refresh_documents",
        "normalize_event",
        "extract_policy",
        "bind_policy",
        "corroborate_fields",
    ]
    owner: str
    input_key: str
    config_version: str = "1"
    dependencies: list[str] = Field(default_factory=list)
    priority: int = 0
    inputs: dict[str, Any] = Field(default_factory=dict)

    @property
    def id(self):
        return hashlib.sha256(
            f"{self.kind}|{self.owner}|{self.input_key}|{self.config_version}".encode()
        ).hexdigest()


class JobRecord(JobSpec):
    status: str = "pending"
    attempts: int = 0
    reason: str = ""
    disposition: str = "success"
    created: datetime = Field(default_factory=lambda: datetime.now(UTC))


class JobLease(Model):
    job: JobRecord
    token: str


class WorkResult(Model):
    payload: dict[str, Any] = Field(default_factory=dict)
    children: list[JobSpec] = Field(default_factory=list)
    disposition: str = "success"
