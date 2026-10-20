from datetime import UTC, date, datetime
from io import StringIO

from icalendar import Calendar
from rich.console import Console


def test_calendar_roundtrip_and_cancellation(tmp_path, event_factory):
    from ca_hpde_tracker.outputs.calendar import write_calendar

    event = event_factory(
        event_id="stable", instruction_available=None, stale=True, price_notes="per day"
    )
    path = tmp_path / "calendar.ics"
    write_calendar([event], path, generated_at=datetime(2026, 10, 19, tzinfo=UTC))
    component = Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]
    assert component.decoded("dtstart") == date(2026, 11, 7)
    assert component.decoded("dtend") == date(2026, 11, 9)
    assert str(component["uid"]) == "stable@ca-hpde-tracker.local"
    assert "Unknown" in str(component["description"])
    assert "Stale" in str(component["description"])
    write_calendar(
        [event.model_copy(update={"cancelled": True})],
        path,
        generated_at=datetime(2026, 10, 20, tzinfo=UTC),
    )
    component = Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]
    assert str(component["status"]) == "CANCELLED"
    assert str(component["uid"]) == "stable@ca-hpde-tracker.local"


def test_terminal_untrusted_markup_and_unknowns(event_factory):
    from ca_hpde_tracker.outputs.terminal import render_terminal

    output = StringIO()
    render_terminal(
        [event_factory(organizer="[red]test[/red]")],
        [],
        console=Console(file=output, width=180, color_system=None),
    )
    assert "[red]test[/red]" in output.getvalue()
    assert "Unknown" in output.getvalue()


def test_unverified_terminal_events_keep_urls_and_conflicts(event_factory):
    from ca_hpde_tracker.outputs.terminal import render_terminal

    output = StringIO()
    event = event_factory(
        registration_url="https://example.com/register",
        conflicts=["Conflicting sound_limit_db: 90, 105"],
        price_notes="Entry fee is per day",
    )
    render_terminal([event], [], console=Console(file=output, width=180, color_system=None))
    text = output.getvalue()
    assert "https://example.com/register" in text
    assert "conflict" in text.lower()
    assert "per day" in text
