import sqlite3

import pytest


def test_additive_v2_migration_keeps_raw_event_and_uid(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository

    path = tmp_path / "events.sqlite3"
    # Build the real old schema using the baseline table names, not a new-schema factory.
    with sqlite3.connect(path) as db:
        db.executescript(
            "CREATE TABLE events(id TEXT PRIMARY KEY,payload TEXT); PRAGMA user_version=2;"
        )
        e = event_factory(event_id="stable-calendar-id", price_usd=50000, cancelled=True)
        db.execute("INSERT INTO events VALUES (?,?)", (e.event_id, e.model_dump_json()))
    repo = Repository(path)
    event = repo.list_events()[0]
    assert event.event_id == "stable-calendar-id" and event.cancelled
    assert event.price_usd is None
    assert event.facts.fields["price"].state == "not_processed"
    with sqlite3.connect(path) as db:
        assert "50000" in db.execute("SELECT payload FROM events").fetchone()[0]
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3


def test_readonly_missing_database_never_creates_files(tmp_path):
    from ca_hpde_tracker.storage import Database

    path = tmp_path / "missing" / "events.sqlite3"
    db = Database(path, readonly=True)
    assert not path.parent.exists()
    with pytest.raises(FileNotFoundError):
        with db.connection():
            pass
