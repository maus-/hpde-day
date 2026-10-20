from datetime import date
from dataclasses import asdict

from .cache import Cache
from .config import Settings
from .extraction.openai import Extractor
from .enrichment import enrich_events, invalidate_changed_rules
from .fetch import Fetcher
from .models import Event, ReviewItem, ScheduleSnapshot, utcnow
from .normalize import normalize
from .repository import Repository
from .sources.base import SourceContext, SourceResult
from .sources.registry import build_sources


async def collect_schedule(
    settings: Settings, *, refresh: bool, offline: bool, today: date
) -> ScheduleSnapshot:
    repository = Repository(settings.cache_dir / "events.sqlite3")
    cache = Cache(settings.cache_dir)
    ai_usage = {}
    if not offline:
        extractor = Extractor(settings, cache)
        try:
            # Sequential sources keep shared registration hosts polite and avoid duplicate bursts.
            for source in build_sources(settings):
                try:
                    async with Fetcher(settings, cache, source.allowed_hosts) as fetcher:
                        result = await source.collect(
                            SourceContext(fetcher, extractor, settings, today, refresh, offline)
                        )
                except Exception as exc:
                    result = SourceResult(
                        source_id=source.source_id,
                        warnings=[f"{type(exc).__name__}: source unavailable"],
                    )
                events: list[Event] = []
                reviews: list[ReviewItem] = list(result.reviews)
                for candidate in result.candidates:
                    item = normalize(candidate, today=today)
                    if isinstance(item, Event):
                        events.append(item)
                    else:
                        reviews.append(item)
                # Candidate review and detail gaps do not invalidate a fully traversed listing.
                repository.apply_source(result, events, reviews)
            await enrich_events(repository, extractor, settings, today=today, refresh=refresh)
            ai_usage = asdict(extractor.budget)
        finally:
            await extractor.close()
    events, health = repository.list_events(), repository.list_health()
    now = utcnow()
    for source_health in health:
        if (
            not source_health.last_success
            or (now - source_health.last_success).total_seconds() >= settings.cache_ttl
        ):
            source_health.stale = True
    for event in events:
        invalidate_changed_rules(event, cache, settings)
        if (now - event.observed_at).total_seconds() >= settings.cache_ttl:
            event.stale = True
    usable = any(e.end_date >= today for e in events) or any(h.state == "verified" for h in health)
    return ScheduleSnapshot(
        events=events,
        health=health,
        reviews=repository.list_reviews(),
        usable=usable,
        ai_usage=ai_usage,
    )
