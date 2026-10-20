def test_activate_clean_state_archives_only_app_data(tmp_path):
    from ca_hpde_tracker.clean_collect import activate_clean_state

    live = tmp_path / "app-cache"
    live.mkdir()
    (live / "old.sqlite3").write_text("old")
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    (fresh / "new.sqlite3").write_text("new")
    env = tmp_path / ".env"
    env.write_text("keep me")
    public = tmp_path / "public"
    public.mkdir()
    (public / "index.html").write_text("keep serving")
    archive = tmp_path / "archive"
    activate_clean_state(live, fresh, archive)
    assert not (live / "old.sqlite3").exists()
    assert (live / "new.sqlite3").read_text() == "new"
    assert (archive / "old.sqlite3").read_text() == "old"
    assert env.read_text() == "keep me" and (public / "index.html").read_text() == "keep serving"


def test_stable_registration_identity_survives_clean_rebuild(tmp_path, event_factory):
    from ca_hpde_tracker.clean_collect import preserve_calendar_ids
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.sources.base import SourceResult

    old = Repository(tmp_path / "old/events.sqlite3")
    new = Repository(tmp_path / "new/events.sqlite3")
    a = event_factory(
        event_id="old-calendar-id",
        registration_url="https://example.com/event",
        observation_keys=["old:1"],
    )
    b = event_factory(
        event_id="fresh-id",
        registration_url="https://example.com/event",
        observation_keys=["new:1"],
    )
    old.apply_source(SourceResult(source_id="old", complete=True), [a], [])
    new.apply_source(SourceResult(source_id="new", complete=True), [b], [])
    preserve_calendar_ids(old.path, new.path)
    loaded = new.list_events()[0]
    assert loaded.event_id == "old-calendar-id"
    assert loaded.observation_keys == ["new:1"]
