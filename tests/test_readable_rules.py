from datetime import UTC, date, datetime
from io import StringIO

from bs4 import BeautifulSoup
from rich.console import Console


def test_outputs_replace_grading_and_origin_with_sourced_rules(tmp_path, event_factory):
    from ca_hpde_tracker.models import (
        RulesReport,
        DrivingGroup,
        DriverRequirement,
        ScheduleSnapshot,
    )
    from ca_hpde_tracker.outputs.html import write_dashboard
    from ca_hpde_tracker.outputs.terminal import render_terminal
    from ca_hpde_tracker.outputs.calendar import write_calendar
    from ca_hpde_tracker.filters import FilterSpec

    event = event_factory(
        rules=RulesReport(
            status="verified",
            groups=[
                DrivingGroup(
                    name="Green",
                    point_by="required",
                    passing_zones="straights",
                    requirements=[
                        DriverRequirement(kind="solo_signoff", text="Solo sign-off required")
                    ],
                )
            ],
        )
    )
    out = StringIO()
    render_terminal([event], [], console=Console(file=out, width=180, color_system=None))
    assert "Point-by required" in out.getvalue()
    assert "Solo sign-off required" in out.getvalue()
    assert "Run-off" not in out.getvalue()
    path = tmp_path / "schedule.html"
    write_dashboard(ScheduleSnapshot(events=[event]), FilterSpec(), path, today=date(2026, 10, 19))
    soup = BeautifulSoup(path.read_text(), "html.parser")
    assert soup.select_one("#point-by")
    assert soup.select_one("#passing-zones")
    assert soup.select_one("#requirement")
    assert not soup.select_one("#novice")
    assert "Aliso Viejo" not in path.read_text()
    assert "ALISO VIEJO" not in path.read_text()
    write_calendar(
        [event], tmp_path / "calendar.ics", generated_at=datetime(2026, 10, 19, tzinfo=UTC)
    )
    from icalendar import Calendar

    description = str(
        Calendar.from_ical((tmp_path / "calendar.ics").read_bytes()).walk("VEVENT")[0][
            "DESCRIPTION"
        ]
    )
    assert "Point-by required" in description
    assert "Instruction: Unknown" not in description
