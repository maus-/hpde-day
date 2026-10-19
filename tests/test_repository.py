from ca_hpde_tracker.sources.base import SourceResult


def test_partial_refresh_retains_old_and_complete_empty_unconfirms(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    event = event_factory(source_ids=["a"], observation_keys=["a:1"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [event], [])
    uid = repo.list_events()[0].event_id
    repo.apply_source(
        SourceResult(source_id="a", complete=False, warnings=["page 2 timed out"]), [], []
    )
    assert repo.list_events()[0].event_id == uid
    assert repo.list_health()[0].stale
    repo.apply_source(SourceResult(source_id="a", complete=True, recognized_empty=True), [], [])
    assert repo.list_events()[0].unconfirmed
    assert not repo.list_events()[0].cancelled


def test_new_source_survives_other_sources_empty(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    for source in ["a", "b"]:
        repo.apply_source(
            SourceResult(source_id=source, complete=True),
            [
                event_factory(
                    registration_url="https://example.com/register",
                    source_ids=[source],
                    observation_keys=[source + ":1"],
                )
            ],
            [],
        )
    repo.apply_source(SourceResult(source_id="a", complete=True, recognized_empty=True), [], [])
    assert len(repo.list_events()) == 1
    assert not repo.list_events()[0].unconfirmed


def test_explicit_cancellation_retains_uid(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    e = event_factory(source_ids=["a"], observation_keys=["a:1"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [e], [])
    uid = repo.list_events()[0].event_id
    repo.apply_source(
        SourceResult(source_id="a", complete=True), [e.model_copy(update={"cancelled": True})], []
    )
    assert repo.list_events()[0].cancelled
    assert repo.list_events()[0].event_id == uid


def test_absorbed_duplicate_does_not_reappear_unconfirmed(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    a = event_factory(
        event_id="original",
        source_ids=["direct"],
        observation_keys=["direct:1"],
        registration_url="https://example.com/direct",
        price_notes="Published starting/base price",
        price_usd=300,
    )
    b = event_factory(
        event_id="duplicate",
        source_ids=["motorsportreg"],
        observation_keys=["msr:1"],
        registration_url="https://www.motorsportreg.com/events/example",
    )
    # Model a database produced by the earlier deduplication logic.
    with repo.connect() as db:
        for e in [a, b]:
            db.execute("INSERT INTO events VALUES (?,?)", (e.event_id, e.model_dump_json()))
    repo.apply_source(SourceResult(source_id="direct", complete=True), [a], [])
    repo.apply_source(SourceResult(source_id="motorsportreg", complete=True), [b], [])
    assert len(repo.list_events()) == 1
    assert not repo.list_events()[0].unconfirmed


def test_enrichment_failure_does_not_make_new_listing_stale(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    result = SourceResult(
        source_id="a", complete=True, enrichment_complete=False, warnings=["detail unavailable"]
    )
    repo.apply_source(result, [event_factory(source_ids=["a"], observation_keys=["a:1"])], [])
    assert not repo.list_events()[0].stale
    assert repo.list_health()[0].last_success is not None
    assert repo.list_health()[0].state == "partial"
    repo.apply_source(SourceResult(source_id="a", complete=True, recognized_empty=True), [], [])
    assert repo.list_events()[0].unconfirmed


def test_partial_listing_marks_only_retained_observations_stale(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    repo = Repository(tmp_path / "events.sqlite3")
    a = event_factory(
        source_ids=["a"], observation_keys=["a:1"], registration_url="https://example.com/one"
    )
    b = event_factory(
        source_ids=["a"], observation_keys=["a:2"], registration_url="https://example.com/two"
    )
    repo.apply_source(SourceResult(source_id="a", complete=True), [a, b], [])
    repo.apply_source(
        SourceResult(source_id="a", complete=False, warnings=["page two failed"]), [a], []
    )
    records = {e.registration_url: e for e in repo.list_events()}
    assert not records[a.registration_url].stale
    assert records[b.registration_url].stale
