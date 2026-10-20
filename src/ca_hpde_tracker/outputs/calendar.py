from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event as CalendarEvent

from ..cache import atomic_write
from ..models import Event
from ..rules import rules_brief
from ..projection import project_event


def build_calendar(events: Sequence[Event], *, generated_at: datetime) -> Calendar:
    calendar = Calendar()
    calendar.add("prodid", "-//ca-hpde-tracker//California HPDE//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", "California HPDE & Track Days")
    for event in events:
        view = project_event(event, event.facts, today=generated_at.date())
        item = CalendarEvent()
        item.add("uid", event.event_id + "@ca-hpde-tracker.local")
        item.add("dtstamp", generated_at.astimezone(UTC))
        item.add("last-modified", event.observed_at.astimezone(UTC))
        item.add("dtstart", event.start_date)
        item.add("dtend", event.end_date + timedelta(days=1))
        item.add("summary", f"{event.organizer} · {event.track_canonical}")
        item.add("location", f"{event.track_canonical} {event.track_config or ''}".strip())
        item.add("status", "CANCELLED" if event.cancelled else "CONFIRMED")
        notes = [
            event.title,
            rules_brief(event.rules),
            f"Group availability: {event.group_availability or 'Unknown; confirm before booking'}",
            f"Sound: {str(event.sound_limit_db) + ' dB' if event.sound_limit_db is not None else 'Unknown'}",
            f"Price: {view['price_display'] if view['price_display'] != '—' else 'Not published'}; {event.price_notes}",
            f"Registration: {event.registration_status}",
            f"{'Stale source; last checked' if event.stale else 'Source checked'}: {event.observed_at.astimezone(ZoneInfo('America/Los_Angeles')):%b %d, %Y %I:%M %p} Pacific",
            "Unconfirmed in current source listings" if event.unconfirmed else "",
            event.notes,
            *event.conflicts,
            event.registration_url or event.details_url or "",
        ]
        for group in event.rules.groups:
            if group.applies_on:
                notes.append(
                    f"{group.name} applies on: {', '.join(str(d) for d in group.applies_on)}"
                )
            if group.coaching:
                notes.append(f"{group.name} coaching: {group.coaching}")
            if group.availability:
                notes.append(f"{group.name} availability: {group.availability}")
        item.add("description", "\n".join(n for n in notes if n))
        if event.registration_url or event.details_url:
            item.add("url", event.registration_url or event.details_url)
        calendar.add_component(item)
    return calendar


def write_calendar(events: Sequence[Event], path: Path, *, generated_at: datetime) -> None:
    atomic_write(path, build_calendar(events, generated_at=generated_at).to_ical())
