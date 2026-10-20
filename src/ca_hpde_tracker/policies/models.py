import hashlib
from pydantic import Field
from ..models import Model, DrivingGroup


class PolicyVersion(Model):
    organizer_id: str
    url: str
    content_hash: str
    semantic_version: str = "1"
    season: int | None = None
    region: str | None = None
    venue: str | None = None
    groups: list[DrivingGroup] = Field(default_factory=list)
    complete: bool = False

    @property
    def policy_id(self):
        return hashlib.sha256(
            f"{self.organizer_id}|{self.url}|{self.content_hash}|{self.semantic_version}|{self.season}|{self.region}|{self.venue}".encode()
        ).hexdigest()


class PolicyBinding(Model):
    event_id: str
    policy_id: str
    event_context: str = ""
    event_url: str = ""
    link_quote: str = ""
    offered_groups: list[str] = Field(default_factory=list)
    group_quotes: dict[str, str] = Field(default_factory=dict)
    aliases: dict[str, str] = Field(default_factory=dict)
