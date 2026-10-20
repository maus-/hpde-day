from datetime import date


def test_model_setting_change_keeps_last_good_rules(event_factory):
    from ca_hpde_tracker.models import RulesReport, DrivingGroup
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.enrichment import invalidate_changed_rules
    import tempfile
    from pathlib import Path

    event = event_factory(
        rules=RulesReport(
            schema_version="6",
            policy_key="old-model",
            groups=[DrivingGroup(name="Green", point_by="required")],
        )
    )
    with tempfile.TemporaryDirectory() as directory:
        invalidate_changed_rules(event, Cache(Path(directory)), Settings())
    assert event.rules.groups[0].point_by == "required"


def test_cached_speed_ventures_fees_recover_without_api(tmp_path, event_factory):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.records import recover_cached_fees
    from pathlib import Path

    cache = Cache(tmp_path)
    url = "https://www.speedventures.com/events/Detail.aspx?id=1038"
    cache.put_document(
        FetchDocument(url=url, content=Path("tests/fixtures/live/sv-detail.html").read_bytes())
    )
    event = event_factory(
        organizer="Speed Ventures",
        start_date=date(2026, 10, 31),
        end_date=date(2026, 10, 31),
        registration_url=url,
    )
    recover_cached_fees(event, cache)
    assert event.price_usd == 340
    assert event.facts.fields["price"].value["amount"] == "340"


def test_public_dashboard_does_not_embed_internal_review_data(tmp_path, event_factory):
    from ca_hpde_tracker.outputs.html import write_dashboard
    from ca_hpde_tracker.models import ScheduleSnapshot, RulesReport
    from ca_hpde_tracker.filters import FilterSpec

    event = event_factory(
        rules=RulesReport(
            warnings=["Rule verification settings changed; prior claims need rechecking"]
        )
    )
    path = tmp_path / "index.html"
    write_dashboard(
        ScheduleSnapshot(events=[event]), FilterSpec(), path, today=date(2026, 10, 19), public=True
    )
    text = path.read_text()
    assert "Rule verification settings changed" not in text
    assert '"retryable"' not in text
    assert '"held_groups"' not in text
