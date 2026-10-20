import argparse
import asyncio
import json
import os
import tempfile
import webbrowser
from collections.abc import Sequence
from contextlib import ExitStack
from pathlib import Path

from rich.console import Console
from rich.text import Text

from .cache import refresh_lock
from .config import Settings
from .filters import FilterSpec, california_today, select_events
from .outputs.calendar import write_calendar
from .outputs.html import write_dashboard
from .outputs.terminal import render_terminal
from .pipeline import collect_schedule
from .sources.registry import build_sources
from .jobs.runner import enrichment_status


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="California HPDE and open track days, with source evidence"
    )
    parser.add_argument("--region", choices=["all", "socal", "norcal"], default="all")
    parser.add_argument(
        "--track", action="append", default=[], help="Track/layout name or ID; repeat for multiple"
    )
    parser.add_argument(
        "--point-by",
        choices=["all", "required", "not_required", "unknown"],
        default="all",
        help="Published passing consent rules",
    )
    parser.add_argument(
        "--passing-zones",
        choices=["all", "straights", "designated", "anywhere", "unknown"],
        default="all",
    )
    parser.add_argument(
        "--requirement",
        choices=[
            "all",
            "unknown",
            "no_prior_experience",
            "prior_experience",
            "minimum_track_days",
            "solo_signoff",
            "instructor",
            "organizer_approval",
        ],
        default="all",
        help="Published entry requirement; must match the same group as passing filters",
    )
    parser.add_argument("--porsche", action="store_true", help="PCA/POC organizers only")
    parser.add_argument(
        "--hide-strict-sound", action="store_true", help="Hide known limits of 92 dB or lower"
    )
    parser.add_argument("--days", choices=["all", "weekend", "weekday"], default="all")
    parser.add_argument("--search", default="")
    parser.add_argument("--export-ics", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument("--offline", action="store_true")
    parser.add_argument("--open", action="store_true", help="Open the generated dashboard")
    parser.add_argument("--sources", help="Comma-separated source IDs; see README")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument(
        "--enrich-only",
        action="store_true",
        help="Resume retained event enrichment without schedule discovery",
    )
    parser.add_argument(
        "--enrichment-status",
        action="store_true",
        help="Read queue/coverage without network requests or output writes",
    )
    parser.add_argument(
        "--retry-enrichment",
        action="store_true",
        help="Reschedule held/retry work within the configured budget",
    )
    args = parser.parse_args(argv)
    if args.retry_enrichment and (args.offline or args.enrichment_status):
        parser.error("Retry requires online enrichment")
    if args.enrichment_status and (
        args.refresh
        or args.enrich_only
        or args.export_ics
        or args.open
        or args.region != "all"
        or args.track
        or args.point_by != "all"
        or args.passing_zones != "all"
        or args.requirement != "all"
        or args.porsche
        or args.hide_strict_sound
        or args.days != "all"
        or args.search
    ):
        parser.error("Status mode cannot be combined with collection or selection flags")
    console = Console()
    errors = Console(stderr=True)
    try:
        settings = Settings.from_env()
        changes = {
            key: getattr(args, key)
            for key in ["output_dir", "cache_dir"]
            if getattr(args, key) is not None
        }
        if args.sources is not None:
            changes["sources"] = [s.strip() for s in args.sources.split(",")]
        settings = Settings.model_validate({**settings.model_dump(), **changes})
        if args.enrichment_status:
            console.print_json(
                data=enrichment_status(
                    settings.cache_dir / "events.sqlite3", today=california_today()
                )
            )
            return 0
        build_sources(settings)  # fail early for a misspelled source ID
        filters = FilterSpec(
            region=args.region,
            tracks=args.track,
            point_by=args.point_by,
            passing_zones=args.passing_zones,
            requirement=args.requirement,
            porsche_only=args.porsche,
            hide_strict_sound=args.hide_strict_sound,
            days=args.days,
            search=args.search,
        )
        today = california_today()
        settings.output_dir.mkdir(parents=True, exist_ok=True)
        with ExitStack() as stack:
            lock_dirs = {settings.output_dir.resolve()}
            if not args.offline:
                lock_dirs.add(settings.cache_dir.resolve())
            for directory in sorted(lock_dirs):
                stack.enter_context(refresh_lock(directory))
            snapshot = asyncio.run(
                collect_schedule(
                    settings,
                    refresh=args.refresh,
                    offline=args.offline,
                    today=today,
                    enrich_only=args.enrich_only,
                    retry_enrichment=args.retry_enrichment,
                )
            )
            selected = select_events(snapshot.events, filters, today=today)
            render_terminal(selected, snapshot.health, console=console)
            if not snapshot.usable:
                errors.print(
                    "No usable source data. Existing output files were preserved. Refresh after checking source warnings."
                )
                return 1
            # Render everything before replacing any previous output artifact.
            with tempfile.TemporaryDirectory(
                prefix=".hpde-output-", dir=settings.output_dir
            ) as temp:
                staging = Path(temp)
                write_dashboard(
                    snapshot, filters, staging / "schedule.html", today=today, public=True
                )
                if args.export_ics:
                    write_calendar(
                        select_events(
                            snapshot.events, filters, today=today, include_cancelled=True
                        ),
                        staging / "hpde_california.ics",
                        generated_at=snapshot.generated_at,
                        public=True,
                    )
                report = {
                    "generated_at": snapshot.generated_at.isoformat(),
                    "sources": [h.model_dump(mode="json") for h in snapshot.health],
                    "review_items": [r.model_dump(mode="json") for r in snapshot.reviews],
                    "ai_usage": snapshot.ai_usage,
                    "coverage": snapshot.coverage,
                    "rule_warnings": [
                        {"event_id": e.event_id, "title": e.title, "warnings": e.rules.warnings}
                        for e in snapshot.events
                        if e.rules.warnings
                    ],
                }
                (staging / "review.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                for path in staging.iterdir():
                    os.replace(path, settings.output_dir / path.name)
        dashboard = (settings.output_dir / "schedule.html").resolve()
        console.print(Text(f"Dashboard: {dashboard}"))
        if args.export_ics:
            console.print(
                Text(f"Calendar: {(settings.output_dir / 'hpde_california.ics').resolve()}")
            )
        if args.open:
            webbrowser.open(dashboard.as_uri())
        return 0
    except KeyboardInterrupt:
        errors.print("Interrupted; previous output files remain available.")
        return 130
    except Exception as exc:
        # Config validation can include input values. Never dump credentials.
        message = str(exc) if isinstance(exc, (OSError, RuntimeError)) else type(exc).__name__
        errors.print(Text(f"Tracker failed: {message}"))
        return 1
