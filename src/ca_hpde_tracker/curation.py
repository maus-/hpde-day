"""Small, explicit car-HPDE eligibility checks—not platform category guesses."""

import re
from typing import Any


def consolidate_roster(events):
    """A calendar/flyer summary is not an extra event beside its checkout listing."""
    rich: dict[tuple, list[Any]] = {}
    for event in events:
        if event.registration_url:
            rich.setdefault(
                (event.organizer, event.start_date, event.end_date, event.track_canonical), []
            ).append(event)
    result = []
    for event in events:
        choices = rich.get(
            (event.organizer, event.start_date, event.end_date, event.track_canonical), []
        )
        if not event.registration_url and any(
            event.layout_id is None or event.layout_id == other.layout_id for other in choices
        ):
            continue
        result.append(event)
    return result


def exclusion_reason(event):
    organizer = event.organizer.lower()
    if "race pace track days" in organizer:
        return "Motorcycle-only organizer"
    if "xtreme xperience" in organizer:
        return "Rental experience / worker registration, not own-car HPDE"
    text = " ".join(
        [
            event.title,
            event.notes,
            getattr(event, "details_summary", ""),
            *getattr(event, "useful_details", []),
        ]
    )
    if re.search(
        r"motorcycle track day|bikes on track|advanced track.day riders|riders meeting", text, re.I
    ):
        return "Motorcycle event"
    if re.search(
        r"worker registration|workers only|staff and volunteers only|registration is for workers",
        text,
        re.I,
    ):
        return "Staff/worker registration"
    if re.search(
        r"open test(?:ing)?|race.prepared cars only|instructors? clinic",
        event.title + " " + event.notes,
        re.I,
    ) and not re.search(r"\bHPDE\b", event.title, re.I):
        return "Race testing or instructor training, not public HPDE"
    if re.search(
        r"cup rac(?:e|ing)|\btime trials?\b|race licens", event.title, re.I
    ) and not re.search(
        r"\bhpde\b|\bpds\b|driver.?s? (?:education|school|clinic)", event.title, re.I
    ):
        return "Race/time-trial program without an explicit HPDE offering"
    years = {int(y) for y in re.findall(r"\b20\d{2}\b", event.title)}
    if years and not years & {event.start_date.year, event.end_date.year}:
        return "Source title and event dates disagree"
    return None
