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
    snapshot: ScheduleSnapshot,
    filters: FilterSpec,
    path: Path,
    *,
    today: date,
    public: bool = False,
    analytics_site: str | None = None,
) -> None:
    events = []
    upcoming = select_events(snapshot.events, FilterSpec(), today=today)
    calendar = build_calendar(upcoming, generated_at=snapshot.generated_at, public=public)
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
        if public:
            # This is a public static artifact, not an export of the local database.
            allowed = {
                "event_id",
                "start_date",
                "end_date",
                "title",
                "track_canonical",
                "track_config",
                "layout_id",
                "region",
                "organizer",
                "organizer_filter",
                "registration_url",
                "official_source_url",
                "details_url",
                "registration_status",
                "sound_limit_db",
                "price_usd",
                "porsche_specific",
                "cancelled",
                "stale",
                "unconfirmed",
                "day_label",
                "view",
                "calendar_event",
                "venue_info",
                "details_summary",
                "useful_details",
                "entry_options",
                "group_availability",
                "observed_at",
                "rules_brief",
            }
            clean = {key: value for key, value in data.items() if key in allowed}
            clean["evidence"] = [
                {"source_url": url} for url in dict.fromkeys(e.source_url for e in event.evidence)
            ]
            clean["conflicts"] = ["Source information differs"] if event.conflicts else []
            clean["rules"] = {
                "groups": data["rules"]["groups"],
                "checked_at": data["rules"]["checked_at"],
                "documents": {},
            }
            clean.pop("rules_brief", None)
            clean["view"] = {
                key: value
                for key, value in clean["view"].items()
                if key
                in {
                    "date_label",
                    "day_label",
                    "price_display",
                    "price_sort",
                    "status_display",
                    "sound_display",
                    "rules_summary",
                    "stale",
                    "conflicting",
                }
            }
            clean["facts"] = {"policy_links": event.facts.policy_links}
            data = clean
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
        "public": public,
        "calendar_header": build_calendar([], generated_at=snapshot.generated_at)
        .to_ical()
        .decode("utf-8")
        .removesuffix("END:VCALENDAR\r\n"),
    }
    if public:
        payload.update(health=[], review_count=0, ai_usage={}, coverage={})
    environment = Environment(
        loader=PackageLoader("ca_hpde_tracker", "templates"),
        autoescape=select_autoescape(default=True),
    )
    script = files("ca_hpde_tracker").joinpath("templates/filters.js").read_text()
    schedule_script = files("ca_hpde_tracker").joinpath("templates/schedule.js").read_text()
    analytics_script = files("ca_hpde_tracker").joinpath("templates/analytics.js").read_text()
    html = environment.get_template("schedule.html.j2").render(
        data=payload,
        filters_script=script,
        schedule_script=schedule_script,
        analytics_origin=f"https://{analytics_site}.goatcounter.com" if analytics_site else None,
        analytics_script=analytics_script,
    )
    atomic_write(path, html.encode())
