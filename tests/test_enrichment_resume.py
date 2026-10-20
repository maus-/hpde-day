from types import SimpleNamespace

from ca_hpde_tracker.cache import Cache
from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.fetch import FetchDocument
from ca_hpde_tracker.repository import Repository
from ca_hpde_tracker.sources.base import SourceResult


async def test_resume_uses_extraction_not_responses_again(tmp_path, event_factory):
    from ca_hpde_tracker.jobs.runner import enrich_retained
    from ca_hpde_tracker.extraction.event_facts import EventProposal
    from ca_hpde_tracker.extraction.openai import Extractor

    url = "https://www.speedventures.com/events/Detail.aspx?id=1038"
    text = "Green group: point-by required. Entry fee: $300 per day."
    cache = Cache(tmp_path)
    doc = FetchDocument(url=url, content=text.encode())
    cache.put_document(doc)
    repo = Repository(tmp_path / "events.sqlite3")
    event = event_factory(
        registration_url=url,
        details_url=url,
        observation_keys=["a:1"],
        source_ids=["speed_ventures"],
    )
    repo.apply_source(SourceResult(source_id="a", complete=True), [event], [])

    class Client:
        def __init__(self):
            self.responses = self
            self.decisions = self
            self.extractions = 0

        async def parse(self, **kwargs):
            self.extractions += 1
            return SimpleNamespace(
                status="completed",
                usage=None,
                output_parsed=EventProposal(
                    groups=[
                        dict(
                            name="Green",
                            point_by="required",
                            evidence=[
                                dict(field=f, source_url=url, quote=text)
                                for f in ["name", "point_by"]
                            ],
                        )
                    ],
                    money=[],
                    offered_groups={"Green": text},
                ),
            )

        async def create(self, **kwargs):
            return SimpleNamespace(
                answers=[
                    SimpleNamespace(
                        type="choice", name=q["name"], choice="supported", confidence=0.99
                    )
                    for q in kwargs["questions"]
                ]
            )

    client = Client()
    settings = Settings(cache_dir=tmp_path, openai_key="test", llm_max_calls=1, host_interval=0)
    await enrich_retained(
        repo,
        Extractor(settings, cache, client=client),
        settings,
        today=event.start_date,
        refresh=False,
    )
    assert client.extractions == 1
    # Deterministic driver-entry evidence must not wait for a blocked group check.
    assert repo.list_events()[0].price_usd == 300
    settings = settings.model_copy(update={"llm_max_calls": 2})
    await enrich_retained(
        repo,
        Extractor(settings, cache, client=client),
        settings,
        today=event.start_date,
        refresh=False,
    )
    assert client.extractions == 1
    loaded = repo.list_events()[0]
    assert loaded.event_id == event.event_id
    assert loaded.rules.groups[0].point_by == "required"
    assert loaded.price_usd == 300


def test_status_only_no_database_creation(tmp_path):
    from ca_hpde_tracker.jobs.runner import enrichment_status

    status = enrichment_status(tmp_path / "none.sqlite3")
    assert status["eligible_events"] == 0
    assert not (tmp_path / "none.sqlite3").exists()
