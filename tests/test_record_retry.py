from types import SimpleNamespace


async def test_explicit_record_retry_bypasses_only_model_result_cache(tmp_path, event_factory):
    from ca_hpde_tracker.records import extract_record, EventRecord
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.extraction.openai import Extractor

    class Client:
        def __init__(self):
            self.responses = self
            self.calls = 0

        async def parse(self, **kwargs):
            self.calls += 1
            return SimpleNamespace(
                status="completed",
                usage=None,
                output_parsed=EventRecord(summary="Published track day details"),
            )

    client = Client()
    ext = Extractor(Settings(openai_key="test"), Cache(tmp_path), client=client)
    event = event_factory()
    docs = [FetchDocument(url="https://example.com/event", content=b"Track day")]
    await extract_record(event, docs, extractor=ext)
    await extract_record(event, docs, extractor=ext)
    assert client.calls == 1
    await extract_record(event, docs, extractor=ext, force=True)
    assert client.calls == 2


async def test_refetched_page_with_the_same_text_keeps_its_record_current(tmp_path, event_factory):
    # Organizer pages carry per-request form tokens, so the bytes differ on every
    # fetch while the readable text does not. The record must follow the new copy.
    from datetime import timedelta

    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.records import (
        EventRecord,
        apply_record,
        extract_record,
        mark_record_freshness,
    )

    class Client:
        def __init__(self):
            self.responses = self
            self.calls = 0

        async def parse(self, **kwargs):
            self.calls += 1
            return SimpleNamespace(
                status="completed",
                usage=None,
                output_parsed=EventRecord(summary="Published track day details"),
            )

    def page(token):
        body = f'<input type="hidden" name="__VIEWSTATE" value="{token}"><p>Track day, $250</p>'
        return FetchDocument(url="https://example.com/event", content=body.encode())

    client = Client()
    cache = Cache(tmp_path)
    ext = Extractor(Settings(openai_key="test"), cache, client=client)
    event = event_factory()

    first = page("one")
    cache.put_document(first)
    apply_record(event, await extract_record(event, [first], extractor=ext))
    assert not mark_record_freshness(event, cache, 43200)

    second = page("two").model_copy(update={"fetched_at": first.fetched_at + timedelta(hours=13)})
    assert second.digest != first.digest
    cache.put_document(second)
    record = await extract_record(event, [second], extractor=ext)
    assert client.calls == 1  # same text: no second model call
    assert record["documents"] == {second.url: second.digest}
    assert record["checked_at"] == second.fetched_at.isoformat()
    apply_record(event, record)
    assert event.record_source_hashes == {second.url: second.digest}
