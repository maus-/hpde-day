from datetime import date
from dataclasses import asdict

from .cache import Cache
from .config import Settings
from .extraction.openai import Extractor
from .enrichment import invalidate_changed_rules
from .jobs.runner import enrichment_status
from .facts.resolve import invalidate_document_facts
from .records import recover_cached_fees, enrich_records, mark_record_freshness
from .fetch import Fetcher
from .models import EMPTY_STATE, Event, ReviewItem, ScheduleSnapshot, utcnow
from .normalize import normalize
from .repository import Repository
from .sources.base import SourceContext, SourceResult
from .sources.registry import RETIRED_SOURCES, build_sources


async def collect_schedule(
    settings: Settings,
    *,
    refresh: bool,
    offline: bool,
    today: date,
    enrich_only: bool = False,
    retry_enrichment: bool = False,
) -> ScheduleSnapshot:
    repository = Repository(settings.cache_dir / "events.sqlite3")
    cache = Cache(settings.cache_dir)
    ai_usage = {}
    if not offline:
        extractor = Extractor(settings, cache)
        shared: dict = {}
        try:
            if not enrich_only:
                for source_id in RETIRED_SOURCES:
                    repository.retire_source(source_id)
            # Sequential sources keep shared registration hosts polite and avoid duplicate bursts.
            for source in [] if enrich_only else build_sources(settings):
                try:
                    async with Fetcher(settings, cache, source.allowed_hosts) as fetcher:
                        result = await source.collect(
                            SourceContext(
                                fetcher, extractor, settings, today, refresh, offline, shared
                            )
                        )
                except Exception as exc:
                    result = SourceResult(
                        source_id=source.source_id,
                        warnings=[f"{type(exc).__name__}: source unavailable"],
                    )
                events: list[Event] = []
                reviews: list[ReviewItem] = list(result.reviews)
                for candidate in result.candidates:
                    if (
                        source.source_id not in {"motorsportreg", "clubregistration"}
                        and not candidate.official_source_url
                    ):
                        candidate.official_source_url = source.start_url
                    item = normalize(candidate, today=today)
                    if isinstance(item, Event):
                        events.append(item)
                    else:
                        reviews.append(item)
                # Candidate review and detail gaps do not invalidate a fully traversed listing.
                repository.apply_source(result, events, reviews)
            if settings.enrichment_max_events:
                await enrich_records(
                    repository,
                    extractor,
                    settings,
                    today=today,
                    refresh=refresh,
                    force=retry_enrichment,
                )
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
        invalidate_document_facts(event, cache)
        recover_cached_fees(event, cache)
        mark_record_freshness(event, cache, settings.cache_ttl)
        if event.rules.schema_version != "queue-1":
            invalidate_changed_rules(event, cache, settings)
        else:
            # Preserve the organizer's last-good facts across model-setting changes.
            for url, hash_ in event.rules.documents.items():
                document = cache.get_document(url)
                if document and document.digest != hash_:
                    event.stale = True
                    break
        if (now - event.observed_at).total_seconds() >= settings.cache_ttl:
            event.stale = True
    usable = any(e.end_date >= today for e in events) or any(
        h.state in {"verified", EMPTY_STATE} for h in health
    )
    return ScheduleSnapshot(
        events=events,
        health=health,
        reviews=repository.list_reviews(),
        usable=usable,
        ai_usage=ai_usage,
        coverage=enrichment_status(settings.cache_dir / "events.sqlite3", today=today),
    )
