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
