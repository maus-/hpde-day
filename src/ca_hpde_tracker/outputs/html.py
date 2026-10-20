from datetime import date
from importlib.resources import files
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from ..cache import atomic_write
from ..filters import FilterSpec, select_events
from ..models import ScheduleSnapshot
from ..normalize import organizer_name
from ..venues import match_venue
from ..rules import group_brief, rules_brief
from .calendar import build_calendar
from ..projection import project_event


def write_dashboard(
    snapshot: ScheduleSnapshot, filters: FilterSpec, path: Path, *, today: date
) -> None:
    events = []
    upcoming = select_events(snapshot.events, FilterSpec(), today=today)
    calendar = build_calendar(upcoming, generated_at=snapshot.generated_at)
    for event, component in zip(upcoming, calendar.subcomponents, strict=True):
        data = event.model_dump(mode="json")
        data["organizer_filter"] = organizer_name(event.organizer)
        # Serialize once with the same standards-compliant library as CLI export.
        # The offline browser selects these VEVENTs without reimplementing escaping/folding.
        data["calendar_event"] = component.to_ical().decode("utf-8")
        data["day_label"] = event.day_label
        venue = match_venue(event.track_canonical, event.track_config)
        data["venue_info"] = venue.model_dump(mode="json") if venue else None
        data["rules_brief"] = rules_brief(event.rules)
        data["view"] = project_event(event, event.facts, today=today)
        data["price_usd"] = data["view"]["price_sort"]
        for group_data, group in zip(data["rules"]["groups"], event.rules.groups, strict=True):
            group_data["brief"] = group_brief(group)
        events.append(data)
    payload = {
        "events": events,
        "health": [h.model_dump(mode="json") for h in snapshot.health],
        "initial": filters.model_dump(mode="json"),
        "today": today.isoformat(),
        "generated_at": snapshot.generated_at.isoformat(),
        "review_count": len(snapshot.reviews),
        "ai_usage": snapshot.ai_usage,
        "coverage": snapshot.coverage,
        "calendar_header": build_calendar([], generated_at=snapshot.generated_at)
        .to_ical()
        .decode("utf-8")
        .removesuffix("END:VCALENDAR\r\n"),
    }
    environment = Environment(
        loader=PackageLoader("ca_hpde_tracker", "templates"),
        autoescape=select_autoescape(default=True),
    )
    script = files("ca_hpde_tracker").joinpath("templates/filters.js").read_text()
    schedule_script = files("ca_hpde_tracker").joinpath("templates/schedule.js").read_text()
    html = environment.get_template("schedule.html.j2").render(
        data=payload, filters_script=script, schedule_script=schedule_script
    )
    atomic_write(path, html.encode())
