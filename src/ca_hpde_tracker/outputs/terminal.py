from collections.abc import Sequence

from rich.console import Console
from rich.table import Table
from rich.text import Text

from ..models import Event, SourceHealth
from ..rules import rules_brief


def render_terminal(
    events: Sequence[Event], health: Sequence[SourceHealth], *, console: Console
) -> None:
    table = Table(title="California HPDE / Track Days", expand=True)
    for column in (
        "Dates",
        "Track / layout",
        "Organizer",
        "Passing / requirements",
        "Sound / price",
        "Registration",
    ):
        table.add_column(column)
    for event in events:
        dates = f"{event.start_date:%Y-%m-%d}" + (
            f" → {event.end_date:%m-%d}" if event.end_date != event.start_date else ""
        )
        state = (
            event.registration_status
            + (" · stale" if event.stale else "")
            + (" · unconfirmed" if event.unconfirmed else "")
            + (" · source conflict" if event.conflicts else "")
        )
        link = event.registration_url or event.details_url
        status = Text(state, style="link " + link if link else "")
        table.add_row(
            Text(dates + "\n" + event.day_label),
            Text(
                f"{event.track_canonical}\n{event.track_config or 'Layout unknown'} · {event.region}",
                style="cyan" if event.region == "SoCal" else "magenta",
            ),
            Text(event.organizer + ("\nPCA / POC" if event.porsche_specific else "")),
            Text(
                rules_brief(event.rules),
                style="cyan" if event.rules.groups else "dim",
            ),
            Text(
                f"{event.sound_limit_db if event.sound_limit_db is not None else 'Unknown'} dB\n{'$' + str(event.price_usd) if event.price_usd is not None else 'Price unknown'}"
            ),
            status,
        )
    console.print(table)
    console.print(
        f"{len(events)} matching events. Rule filters describe published groups, not driver suitability."
    )
    for event in events:
        if event.price_notes:
            console.print(Text(f"{event.start_date} · {event.organizer}: {event.price_notes}"))
        for conflict in event.conflicts:
            console.print(Text(f"Source conflict: {conflict.replace('_', ' ')}", style="yellow"))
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
