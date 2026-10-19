from collections.abc import Sequence

from rich.console import Console
from rich.table import Table
from rich.text import Text

from ..models import Event, SourceHealth
from ..venues import match_venue


def render_terminal(
    events: Sequence[Event], health: Sequence[SourceHealth], *, console: Console
) -> None:
    table = Table(title="California HPDE / Track Days", expand=True)
    for column in (
        "Dates",
        "Track / layout",
        "Organizer",
        "Instruction",
        "Sound / price",
        "Registration",
    ):
        table.add_column(column)
    for event in events:
        instruction = (
            "Available"
            if event.instruction_available is True
            else "Not offered"
            if event.instruction_available is False
            else "Unknown"
        )
        venue = match_venue(event.track_canonical, event.track_config)
        travel = (
            f"\n~{venue.miles} mi · {venue.hours} h\nRun-off: {venue.safety_rating}"
            if venue
            else ""
        )
        dates = f"{event.start_date:%Y-%m-%d}" + (
            f" → {event.end_date:%m-%d}" if event.end_date != event.start_date else ""
        )
        state = (
            event.registration_status
            + (" · stale" if event.stale else "")
            + (" · unconfirmed" if event.unconfirmed else "")
        )
        link = event.registration_url or event.details_url
        status = Text(state, style="link " + link if link else "")
        table.add_row(
            Text(dates + "\n" + event.day_label),
            Text(
                f"{event.track_canonical}\n{event.track_config or 'Layout unknown'} · {event.region}{travel}",
                style="cyan" if event.region == "SoCal" else "magenta",
            ),
            Text(event.organizer + ("\nPCA / POC" if event.porsche_specific else "")),
            Text(
                instruction + ("\n" + event.group_availability if event.group_availability else ""),
                style="green" if event.instruction_available else "yellow",
            ),
            Text(
                f"{event.sound_limit_db if event.sound_limit_db is not None else 'Unknown'} dB\n{'$' + str(event.price_usd) if event.price_usd is not None else 'Price unknown'}"
            ),
            status,
        )
    console.print(table)
    console.print(
        f"{len(events)} matching events. Instruction offered does not guarantee a novice seat."
    )
    for event in events:
        details = " | ".join(
            n for n in [event.novice_details, event.price_notes, event.notes, *event.conflicts] if n
        )
        if details:
            console.print(Text(f"{event.start_date} · {event.organizer}: {details}"))
        if event.registration_url or event.details_url:
            console.print(Text(event.registration_url or event.details_url or ""))
    for source in health:
        warning = "; ".join(source.warnings[:3])
        console.print(
            Text(
                f"{source.source_id}: {source.state}{' · stale' if source.stale else ''} · {source.count} observations"
                + (f" — {warning}" if warning else ""),
                style="yellow" if source.warnings or source.stale else "dim",
            )
        )
