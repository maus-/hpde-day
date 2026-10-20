async def test_empty_llm_result_is_not_authoritative_empty_schedule(tmp_path):
    from datetime import date
    from types import SimpleNamespace
    from ca_hpde_tracker.sources.official import OrganizerSource, OrganizerConfig, OfficialSchedule
    from ca_hpde_tracker.sources.base import SourceContext
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.extraction.openai import Extractor

    class Client:
        @property
        def responses(self):
            return self

        async def parse(self, **kwargs):
            return SimpleNamespace(status="completed", output_parsed=OfficialSchedule(events=[]))

    settings = Settings(openai_key="test")
    extractor = Extractor(settings, Cache(tmp_path), client=Client())
    source = OrganizerSource(OrganizerConfig("club", "Club", "https://example.com/calendar"))
    result = await source.discover(
        FetchDocument(url=source.start_url, content=b"<h1>Welcome to our club</h1>"),
        SourceContext(None, extractor, settings, date(2026, 10, 19)),
    )
    assert not result.complete
