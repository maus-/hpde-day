from datetime import UTC, datetime, timedelta


def test_fenced_completion_and_persistent_result(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.jobs.store import JobStore
    from ca_hpde_tracker.jobs.models import JobSpec, WorkResult

    store = JobStore(Database(tmp_path / "db.sqlite3"))
    now = datetime(2026, 10, 19, tzinfo=UTC)
    spec = JobSpec(kind="normalize_event", owner="one", input_key="hash")
    assert store.enqueue(spec, now=now) == store.enqueue(spec, now=now)
    first = store.claim_next(now=now, worker_id="one")
    assert store.claim_next(now=now, worker_id="two") is None
    second = store.claim_next(now=now + timedelta(seconds=301), worker_id="two")
    assert not store.commit_result(
        first, WorkResult(payload={"value": "old"}), now=now + timedelta(seconds=302)
    )
    assert store.commit_result(
        second, WorkResult(payload={"value": "new"}), now=now + timedelta(seconds=303)
    )
    assert store.result(second.job.id)["value"] == "new"


def test_budget_pause_dependency_and_retry(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.jobs.store import JobStore
    from ca_hpde_tracker.jobs.models import JobSpec, WorkResult

    store = JobStore(Database(tmp_path / "db.sqlite3"))
    now = datetime(2026, 10, 19, tzinfo=UTC)
    parent = store.enqueue(JobSpec(kind="normalize_event", owner="one", input_key="first"), now=now)
    store.enqueue(
        JobSpec(kind="corroborate_fields", owner="one", input_key="second", dependencies=[parent]),
        now=now,
    )
    lease = store.claim_next(now=now, worker_id="a")
    store.defer(lease, "budget", now=now)
    assert store.list_current()[0].attempts == 0
    lease = store.claim_next(now=now, worker_id="a")
    store.commit_result(lease, WorkResult(payload={"raw": "extraction"}), now=now)
    lease = store.claim_next(now=now, worker_id="a")
    assert lease.job.kind == "corroborate_fields"
    store.fail(lease, "timeout", now=now)
    assert store.claim_next(now=now, worker_id="b") is None
    assert store.claim_next(now=now + timedelta(seconds=61), worker_id="b") is not None


def test_fairness_persists_and_blocked_jobs_do_not_starve(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.jobs.store import JobStore
    from ca_hpde_tracker.jobs.models import JobSpec, WorkResult

    db = Database(tmp_path / "db.sqlite3")
    store = JobStore(db)
    now = datetime(2026, 10, 19, tzinfo=UTC)
    old = store.enqueue(
        JobSpec(kind="normalize_event", owner="old", input_key="old", priority=0),
        now=now - timedelta(days=1),
    )
    for i in range(5):
        store.enqueue(
            JobSpec(kind="normalize_event", owner=str(i), input_key=str(i), priority=10), now=now
        )
    for _ in range(3):
        lease = store.claim_next(now=now, worker_id="a")
        store.commit_result(lease, WorkResult(), now=now)
    assert JobStore(db).claim_next(now=now, worker_id="b").job.id == old
