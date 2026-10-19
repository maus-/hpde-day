from datetime import date
from importlib.resources import files
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from ..cache import atomic_write
from ..filters import FilterSpec, select_events
from ..models import ScheduleSnapshot
from ..venues import match_venue


def write_dashboard(
    snapshot: ScheduleSnapshot, filters: FilterSpec, path: Path, *, today: date
) -> None:
    events = []
    for event in select_events(snapshot.events, FilterSpec(), today=today):
        data = event.model_dump(mode="json")
        data["day_label"] = event.day_label
        venue = match_venue(event.track_canonical, event.track_config)
        data["travel"] = venue.model_dump(mode="json") if venue else None
        events.append(data)
    payload = {
        "events": events,
        "health": [h.model_dump(mode="json") for h in snapshot.health],
        "initial": filters.model_dump(mode="json"),
        "today": today.isoformat(),
        "generated_at": snapshot.generated_at.isoformat(),
        "review_count": len(snapshot.reviews),
    }
    environment = Environment(
        loader=PackageLoader("ca_hpde_tracker", "templates"),
        autoescape=select_autoescape(default=True),
    )
    script = files("ca_hpde_tracker").joinpath("templates/filters.js").read_text()
    html = environment.get_template("schedule.html.j2").render(data=payload, filters_script=script)
    atomic_write(path, html.encode())
