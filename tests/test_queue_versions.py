from datetime import UTC, datetime


def test_obsolete_semantic_jobs_are_not_retried(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.jobs.store import JobStore
    from ca_hpde_tracker.jobs.models import JobSpec
    from ca_hpde_tracker.jobs.runner import supersede_outdated
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.event_facts import VERSION

    store = JobStore(Database(tmp_path / "db.sqlite3"))
    now = datetime.now(UTC)
    settings = Settings()
    old = store.enqueue(
        JobSpec(kind="normalize_event", owner="one", input_key="same", config_version="old"),
        now=now,
    )
    new = store.enqueue(
        JobSpec(
            kind="normalize_event",
            owner="one",
            input_key="same",
            config_version=VERSION + settings.rules_model,
        ),
        now=now,
    )
    supersede_outdated(store, settings)
    assert store.claim_next(now=now, worker_id="a").job.id == new
    assert old not in {j.id for j in store.list_current()}
