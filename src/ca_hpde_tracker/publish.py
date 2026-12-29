"""Publish only sanitized static artifacts, never the project or API credentials."""

import argparse
import os
import asyncio
import tempfile
from pathlib import Path
from dataclasses import asdict

from .cache import Cache, refresh_lock
from .config import Settings
from .extraction.openai import Extractor
from .filters import FilterSpec, california_today
from .models import ScheduleSnapshot
from .outputs.html import write_dashboard
from .outputs.calendar import write_calendar
from .repository import Repository
from .records import enrich_records, recover_cached_fees, mark_record_freshness
from .curation import exclusion_reason, consolidate_roster


async def publish(settings, *, online=False):
    today = california_today()
    usage = {}
    with refresh_lock(settings.cache_dir):
        repo = Repository(settings.cache_dir / "events.sqlite3")
        cache = Cache(settings.cache_dir)
        if online:
            extractor = Extractor(settings, cache)
            try:
                await enrich_records(repo, extractor, settings, today=today, refresh=False)
                usage = asdict(extractor.budget)
            finally:
                await extractor.close()
        events = repo.list_events()
        for event in events:
            recover_cached_fees(event, cache)
            mark_record_freshness(event, cache, settings.cache_ttl)
        upcoming = [
            e
            for e in consolidate_roster(events)
            if e.end_date >= today and not e.cancelled and not exclusion_reason(e)
        ]
        if not upcoming:
            raise RuntimeError("No upcoming events; last public build preserved")
        # Internal queue/model fingerprints are deliberately not a publication gate.
        snapshot = ScheduleSnapshot(events=upcoming, usable=True)
        out = Path("public")
        out.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".publish-", dir=out) as staging_dir:
            staging = Path(staging_dir)
            write_dashboard(
                snapshot,
                FilterSpec(),
                staging / "index.html",
                today=today,
                public=True,
                analytics_site=settings.goatcounter_site,
            )
            write_calendar(
                upcoming,
                staging / "hpde_california.ics",
                generated_at=snapshot.generated_at,
                public=True,
            )
            for path in staging.iterdir():
                path.chmod(0o644)
                os.replace(path, out / path.name)
        print(
            f"Published {len(upcoming)} events; {sum(e.price_usd is not None or bool(e.entry_options) for e in upcoming)} events with entry fees/options; {sum(bool(e.details_summary or e.rules.groups) for e in upcoming)} events with details."
        )
        if usage:
            print(f"API usage: {usage}")


def main():
    parser = argparse.ArgumentParser(description="Publish a sanitized static schedule to ./public")
    parser.add_argument(
        "--enrich",
        action="store_true",
        help="Fetch public event details and use OpenAI to improve records",
    )
    args = parser.parse_args()
    asyncio.run(publish(Settings.from_env(), online=args.enrich))


if __name__ == "__main__":
    main()
