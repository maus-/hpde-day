from datetime import date


def test_refresh_without_fee_keeps_last_good_fee(tmp_path, event_factory):
    from ca_hpde_tracker.repository import Repository
    from ca_hpde_tracker.sources.base import SourceResult
    from ca_hpde_tracker.rules import event_fingerprint

    repo = Repository(tmp_path / "events.sqlite3")
    event = event_factory(observation_keys=["a:1"])
    repo.apply_source(SourceResult(source_id="a", complete=True), [event], [])
    record = {
        "event_context": event_fingerprint(event),
        "summary": "A real track day",
        "fees": [
            {
                "amount": "300",
                "currency": "USD",
                "basis": "day",
                "conditions": "",
                "quote": "Entry fee: $300",
                "source_url": "https://example.com/event",
                "is_floor": False,
            }
        ],
        "groups": [],
        "useful_details": ["Five sessions"],
        "documents": {"https://example.com/event": "old"},
        "checked_at": "2026-10-19T00:00:00+00:00",
    }
    repo.save_record(event, record)
    repo.save_record(event, {**record, "summary": "Updated session details", "fees": []})
    loaded = repo.list_events()[0]
    assert loaded.price_usd == 300
    assert loaded.details_summary == "Updated session details"


def test_multiple_entry_options_stay_visible_in_table(event_factory):
    from ca_hpde_tracker.projection import project_event

    event = event_factory(
        entry_options=[
            {"amount": "300", "basis": "day", "conditions": "Single day", "is_floor": False},
            {"amount": "500", "basis": "weekend", "conditions": "Both days", "is_floor": False},
        ]
    )
    view = project_event(event, event.facts, today=date(2026, 10, 19))
    assert "$300" in view["price_display"]
    assert "$500" in view["price_display"]
    assert "day" in view["price_display"] and "weekend" in view["price_display"]
