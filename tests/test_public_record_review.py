from datetime import UTC, datetime


def test_public_calendar_strips_internal_notes(tmp_path, event_factory):
    from ca_hpde_tracker.outputs.calendar import write_calendar
    from icalendar import Calendar

    event = event_factory(
        notes="INTERNAL_NOTES_FIELD",
        price_notes="INTERNAL_PRICE_NOTE",
        conflicts=["Conflicting price_usd: 300, 340"],
        details_summary="Five sessions with coached groups.",
    )
    path = tmp_path / "public.ics"
    write_calendar([event], path, generated_at=datetime.now(UTC), public=True)
    text = path.read_text()
    assert "INTERNAL_" not in text and "price_usd" not in text
    assert "unverified" not in text
    description = str(Calendar.from_ical(path.read_bytes()).walk("VEVENT")[0]["description"])
    assert "Five sessions with coached groups." in description
    assert "Sources differ" in description


def test_changed_record_is_kept_but_marked_stale(tmp_path, event_factory):
    from ca_hpde_tracker.records import apply_record, mark_record_freshness
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.rules import event_fingerprint

    cache = Cache(tmp_path)
    old = FetchDocument(url="https://example.com/event", content=b"Old fee")
    cache.put_document(FetchDocument(url=old.url, content=b"New fee"))
    event = event_factory()
    apply_record(
        event,
        {
            "event_context": event_fingerprint(event),
            "summary": "Last known details",
            "fees": [
                {
                    "amount": "300",
                    "basis": "day",
                    "conditions": "",
                    "quote": "$300",
                    "source_url": old.url,
                    "is_floor": False,
                }
            ],
            "documents": {old.url: old.digest},
            "checked_at": old.fetched_at.isoformat(),
        },
    )
    mark_record_freshness(event, cache, 43200)
    assert event.price_usd == 300
    assert event.stale


async def test_failed_enrichment_is_reported_locally(tmp_path, event_factory, monkeypatch, caplog):
    from ca_hpde_tracker import records
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.sources.base import SourceResult
    from ca_hpde_tracker.fetch import FetchDocument

    settings = Settings(cache_dir=tmp_path, openai_key="secret-not-for-output")
    repo = Repository(tmp_path / "events.sqlite3")
    event = event_factory(observation_keys=["a:1"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [event], [])

    async def documents(*args, **kwargs):
        return [FetchDocument(url="https://example.com/event", content=b"event")], []

    async def failure(*args, **kwargs):
        raise RuntimeError("secret-not-for-output")

    monkeypatch.setattr(records, "collect_record_documents", documents)
    monkeypatch.setattr(records, "extract_record", failure)
    ext = Extractor(settings, Cache(tmp_path))
    await records.enrich_records(repo, ext, settings, today=event.start_date)
    assert ext.budget.record_failures == 1
    assert "RuntimeError" in caplog.text
    assert "secret-not-for-output" not in caplog.text
