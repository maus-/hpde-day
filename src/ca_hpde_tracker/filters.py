from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator

from .models import DrivingGroup, Event, Model, PointBy, PassingZones, RequirementKind
from .normalize import organizer_name
from .curation import exclusion_reason, consolidate_roster


def california_today() -> date:
    return datetime.now(ZoneInfo("America/Los_Angeles")).date()


class FilterSpec(Model):
    region: Literal["all", "northwest", "norcal", "socal", "southwest"] = "all"
    tracks: list[str] = Field(default_factory=list)
    organizers: list[str] = Field(default_factory=list)
    point_by: Literal["all"] | PointBy = "all"
    passing_zones: Literal["all"] | PassingZones = "all"
    requirement: Literal["all", "unknown"] | RequirementKind = "all"
    porsche_only: bool = False
    hide_strict_sound: bool = False
    days: Literal["all", "weekend", "weekday"] = "all"
    search: str = ""

    @field_validator("organizers")
    @classmethod
    def canonical_organizers(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(organizer_name(value) for value in values))


def has_rule_filters(filters: FilterSpec) -> bool:
    return any(
        value != "all" for value in (filters.point_by, filters.passing_zones, filters.requirement)
    )


def matching_groups(
    event: Event, filters: FilterSpec, *, today: date | None = None
) -> list[DrivingGroup]:
    groups = event.rules.groups or [DrivingGroup(name="Rules unverified", scope="event")]
    return [
        group
        for group in groups
        if (
            not group.applies_on
            or any(
                (today is None or day >= today)
                and (
                    filters.days == "all"
                    or (day.weekday() >= 5 if filters.days == "weekend" else day.weekday() < 5)
                )
                for day in group.applies_on
            )
        )
        if (filters.point_by == "all" or group.point_by == filters.point_by)
        and (filters.passing_zones == "all" or group.passing_zones == filters.passing_zones)
        and (
            filters.requirement == "all"
            or (filters.requirement == "unknown" and not group.requirements)
            or any(r.kind == filters.requirement for r in group.requirements)
        )
    ]


def select_events(
    events: Sequence[Event], filters: FilterSpec, *, today: date, include_cancelled: bool = False
) -> list[Event]:
    selected = []
    organizers = {name.lower() for name in filters.organizers}
    for e in consolidate_roster(events):
        if exclusion_reason(e):
            continue
        if e.end_date < today or (e.cancelled and not include_cancelled):
            continue
        if filters.region != "all" and e.region.lower() != filters.region:
            continue
        if organizers and organizer_name(e.organizer).lower() not in organizers:
            continue
        track = f"{e.track_canonical} {e.track_config or ''} {e.layout_id or ''}".lower()
        if filters.tracks and not any(t.lower() in track for t in filters.tracks):
            continue
        if has_rule_filters(filters) and not matching_groups(e, filters, today=today):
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
