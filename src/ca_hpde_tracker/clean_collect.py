"""A fresh official-source collection, staged before replacing active app state."""

import argparse
import asyncio
import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from collections import defaultdict

from .config import Settings
from .cache import refresh_lock
from .filters import california_today
from .models import Event
from .pipeline import collect_schedule
from .reconcile import registration_key
from .publish import publish
from .curation import exclusion_reason


def activate_clean_state(live: Path, fresh: Path, archive: Path):
    if live.resolve() == fresh.resolve() or archive.exists():
        raise ValueError("Clean-state paths must be distinct; archive must not exist")
    if not fresh.is_dir():
        raise ValueError("Fresh collection directory missing")
    archive.parent.mkdir(parents=True, exist_ok=True)
    with refresh_lock(live):
        if live.exists():
            os.replace(live, archive)
        try:
            os.replace(fresh, live)
        except Exception:
            if archive.exists():
                os.replace(archive, live)
            raise


def preserve_calendar_ids(old_db: Path, new_db: Path):
    if not old_db.exists():
        return 0
    with sqlite3.connect(f"file:{old_db}?mode=ro", uri=True) as old:
        historical = [
            Event.model_validate_json(r[0]) for r in old.execute("SELECT payload FROM events")
        ]
    identities = defaultdict(set)
    for e in historical:
        if e.registration_url:
            identities[
                (registration_key(e.registration_url), e.start_date, e.end_date, e.track_canonical)
            ].add(e.event_id)
    changed = 0
    used = set()
    with sqlite3.connect(new_db) as new:
        rows = new.execute("SELECT id,payload FROM events").fetchall()
        for current, payload in rows:
            e = Event.model_validate_json(payload)
            matches = identities.get(
                (registration_key(e.registration_url), e.start_date, e.end_date, e.track_canonical),
                set(),
            )
            if len(matches) != 1:
                continue
            previous = next(iter(matches))
            if previous in used or previous == current:
                continue
            used.add(previous)
            e.event_id = previous
            new.execute("DELETE FROM events WHERE id=?", (current,))
            new.execute("INSERT INTO events VALUES (?,?)", (previous, e.model_dump_json()))
            for table in ["event_records", "rule_reports", "resolved_facts"]:
                new.execute(f"UPDATE {table} SET event_id=? WHERE event_id=?", (previous, current))
            for key, observed in new.execute("SELECT key,payload FROM observations").fetchall():
                observation = Event.model_validate_json(observed)
                if set(e.observation_keys) & set(observation.observation_keys):
                    observation.event_id = previous
                    new.execute(
                        "UPDATE observations SET payload=? WHERE key=?",
                        (observation.model_dump_json(), key),
                    )
            changed += 1
    return changed


async def run_clean(settings: Settings, *, publish_after=True):
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    live = settings.cache_dir.resolve()
    fresh = live.with_name(live.name + ".clean-" + stamp)
    archive = live.with_name(live.name + ".archive-" + stamp)
    if fresh.exists():
        raise RuntimeError("Fresh state path already exists")
    print(f"Collecting into empty state: {fresh}", flush=True)
    staged = settings.model_copy(update={"cache_dir": fresh})
    snapshot = await collect_schedule(
        staged, refresh=False, offline=False, today=california_today()
    )
    included = [
        e
        for e in snapshot.events
        if e.end_date >= california_today() and not e.cancelled and not exclusion_reason(e)
    ]
    successful = [h for h in snapshot.health if h.count > 0]
    if not included or len(successful) < 3:
        raise RuntimeError(
            f"Clean collection incomplete: {len(included)} events / {len(successful)} sources; live state and public build preserved"
        )
    preserved = preserve_calendar_ids(live / "events.sqlite3", fresh / "events.sqlite3")
    report = {
        "collected_at": datetime.now(UTC).isoformat(),
        "events": len(included),
        "calendar_ids_preserved": preserved,
        "sources": [h.model_dump(mode="json") for h in snapshot.health],
        "ai_usage": snapshot.ai_usage,
        "active_state": str(live),
        "archive": str(archive),
        "broad_msr_discovery": False,
    }
    (fresh / "clean-collection-report.json").write_text(json.dumps(report, indent=2))
    activate_clean_state(live, fresh, archive)
    print(
        f"Clean collection activated: {len(included)} events; {preserved} calendar IDs preserved. Old state archived at {archive}",
        flush=True,
    )
    if publish_after:
        await publish(settings, online=False)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Archive active event/cache/AI state and replace it with a fresh organizer-first collection; preserve keys and hosting"
    )
    parser.add_argument(
        "--yes", action="store_true", help="Confirm replacement of this app collection state"
    )
    args = parser.parse_args()
    if not args.yes:
        parser.error(
            "Use --yes to confirm clean collection; code, .env and hosting are not removed"
        )
    asyncio.run(run_clean(Settings.from_env()))


if __name__ == "__main__":
    main()
