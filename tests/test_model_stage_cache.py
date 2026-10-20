from types import SimpleNamespace

from ca_hpde_tracker.cache import Cache
from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.fetch import FetchDocument


async def test_extraction_persisted_before_decisions_and_reused(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.event_facts import (
        extract_event_facts,
        ExtractionBundle,
        EventProposal,
    )
    from ca_hpde_tracker.extraction.openai import Extractor

    class Client:
        def __init__(self):
            self.responses = self
            self.calls = 0

        async def parse(self, **kwargs):
            self.calls += 1
            return SimpleNamespace(
                status="completed",
                output_parsed=EventProposal(groups=[], money=[], offered_groups={}),
                usage=None,
            )

    client = Client()
    cache = Cache(tmp_path)
    bundle = ExtractionBundle(
        documents=[FetchDocument(url="https://example.com/", content=b"HPDE: details")],
        context={"organizer": "HOD"},
    )
    result = await extract_event_facts(
        bundle, extractor=Extractor(Settings(openai_key="test"), cache, client=client)
    )
    assert result["complete"]
    result2 = await extract_event_facts(
        bundle,
        extractor=Extractor(
            Settings(openai_key="test", decisions_min_confidence=0.99), cache, client=client
        ),
    )
    assert result2 == result
    assert client.calls == 1


async def test_unverifiable_money_and_quotes_do_not_publish(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.classify import classify_artifact
    from ca_hpde_tracker.extraction.openai import Extractor

    artifact = {
        "groups": [],
        "money": [
            {
                "amount": "25",
                "category": "driver_entry",
                "basis": "day",
                "evidence": [{"url": "https://example.com/", "quote": "invented fee"}],
            }
        ],
        "complete": True,
        "documents": {"https://example.com/": "hash"},
        "texts": {"https://example.com/": "Passenger fee: $25"},
        "context": {},
        "offered_groups": {},
    }
    result = await classify_artifact(
        artifact, event_factory(), extractor=Extractor(Settings(), Cache(tmp_path))
    )
    assert result["price"]["state"] != "published"
