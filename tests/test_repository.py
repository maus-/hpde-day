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
