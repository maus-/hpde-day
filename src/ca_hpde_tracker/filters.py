from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator

from .models import Event, Model
from .normalize import organizer_name


def california_today() -> date:
    return datetime.now(ZoneInfo("America/Los_Angeles")).date()


class FilterSpec(Model):
    region: Literal["all", "socal", "norcal"] = "all"
    tracks: list[str] = Field(default_factory=list)
    organizers: list[str] = Field(default_factory=list)
    novice_only: bool = False
    porsche_only: bool = False
    hide_strict_sound: bool = False
    days: Literal["all", "weekend", "weekday"] = "all"
    search: str = ""

    @field_validator("organizers")
    @classmethod
    def canonical_organizers(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(organizer_name(value) for value in values))


def select_events(
    events: Sequence[Event], filters: FilterSpec, *, today: date, include_cancelled: bool = False
) -> list[Event]:
    selected = []
    organizers = {name.lower() for name in filters.organizers}
    for e in events:
        if e.end_date < today or (e.cancelled and not include_cancelled):
            continue
        if filters.region != "all" and e.region.lower() != filters.region:
            continue
        if organizers and organizer_name(e.organizer).lower() not in organizers:
            continue
        track = f"{e.track_canonical} {e.track_config or ''} {e.layout_id or ''}".lower()
        if filters.tracks and not any(t.lower() in track for t in filters.tracks):
            continue
        if filters.novice_only and (
            e.instruction_available is not True or e.novice_friendly is False
        ):
            continue
        if filters.porsche_only and not e.porsche_specific:
            continue
        if filters.hide_strict_sound and e.sound_limit_db is not None and e.sound_limit_db <= 92:
            continue
        if filters.days != "all":
            days = [
                (e.start_date + timedelta(days=i)).weekday()
                for i in range((e.end_date - e.start_date).days + 1)
            ]
            if not any((d >= 5) if filters.days == "weekend" else (d < 5) for d in days):
                continue
        if filters.search.lower() not in f"{e.title} {e.organizer} {track}".lower():
            continue
        selected.append(e)
    return sorted(
        selected, key=lambda e: (e.start_date, e.track_canonical, e.organizer, e.event_id)
    )
