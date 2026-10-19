from datetime import date

from ca_hpde_tracker.config import Settings
from ca_hpde_tracker.sources.base import Source, SourceResult


async def test_failure_isolation_and_offline_retention(tmp_path, monkeypatch, candidate_factory):
    from ca_hpde_tracker import pipeline

    class Good(Source):
        source_id = "test"

        async def collect(self, context):
            return SourceResult(
                source_id=self.source_id, complete=True, candidates=[candidate_factory()]
            )

    class Broken(Source):
        source_id = "broken"

        async def collect(self, context):
            raise RuntimeError("layout changed")

    monkeypatch.setattr(pipeline, "build_sources", lambda settings: [Good(), Broken()])
    settings = Settings(cache_dir=tmp_path)
    snapshot = await pipeline.collect_schedule(
        settings, refresh=False, offline=False, today=date(2026, 10, 19)
    )
    assert snapshot.usable
    assert len(snapshot.events) == 1
    assert any(h.source_id == "broken" and h.warnings for h in snapshot.health)
    offline = await pipeline.collect_schedule(
        settings, refresh=False, offline=True, today=date(2026, 10, 19)
    )
    assert offline.events[0].event_id == snapshot.events[0].event_id


async def test_total_failure_vs_authoritative_empty(tmp_path, monkeypatch):
    from ca_hpde_tracker import pipeline

    class Empty(Source):
        source_id = "empty"

        async def collect(self, context):
            return SourceResult(source_id=self.source_id, complete=True, recognized_empty=True)

    monkeypatch.setattr(pipeline, "build_sources", lambda settings: [Empty()])
    snapshot = await pipeline.collect_schedule(
        Settings(cache_dir=tmp_path), refresh=False, offline=False, today=date(2026, 10, 19)
    )
    assert snapshot.usable
    assert snapshot.events == []
