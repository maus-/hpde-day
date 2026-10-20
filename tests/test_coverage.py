from datetime import UTC, datetime, date, timedelta


def test_changed_or_incomplete_results_do_not_count_as_checked(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.sources.base import SourceResult
    from ca_hpde_tracker.jobs.store import JobStore
    from ca_hpde_tracker.jobs.models import JobSpec, WorkResult
    from ca_hpde_tracker.jobs.runner import enrichment_status
    from ca_hpde_tracker.rules import event_fingerprint

    repo = Repository(tmp_path / "events.sqlite3")
    e = event_factory(observation_keys=["one"], source_ids=["a"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [e], [])
    store = JobStore(repo.database)
    now = datetime.now(UTC)
    spec = JobSpec(kind="corroborate_fields", owner=e.event_id, input_key="one")
    store.enqueue(spec, now=now)
    lease = store.claim_next(now=now, worker_id="test")
    store.commit_result(
        lease,
        WorkResult(payload={"complete": False, "context_key": event_fingerprint(e)}),
        now=now + timedelta(seconds=1),
    )
    assert enrichment_status(repo.path, today=date(2026, 10, 19))["checked_events"] == 0


def test_same_budget_covers_all_jobs(tmp_path, event_factory):
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.cache import Cache

    ext = Extractor(
        Settings(openai_key="test", llm_max_calls=2, llm_budget_usd=0.1), Cache(tmp_path)
    )
    assert ext.reserve(1000, 1000, rule_enrichment=True) is None
    assert ext.reserve(1000, 0, decisions=True) is None
    assert ext.reserve(1000, 1000) is not None
    assert ext.budget.calls == 2
