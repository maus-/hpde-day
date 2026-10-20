from datetime import date


async def test_two_venues_on_same_date_do_not_collapse(tmp_path):
    from ca_hpde_tracker.sources.official import OrganizerSource, OrganizerConfig
    from ca_hpde_tracker.sources.base import SourceContext
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import FetchDocument

    html = b"""<script type="application/ld+json">[{"@type":"Event","name":"HPDE at Thunderhill","startDate":"2026-11-07","location":{"name":"Thunderhill East"}},{"@type":"Event","name":"HPDE at Buttonwillow","startDate":"2026-11-07","location":{"name":"Buttonwillow Classic"}}]</script>"""

    class Fetcher:
        async def fetch(self, url, **kwargs):
            return FetchDocument(url=url, content=html)

    source = OrganizerSource(OrganizerConfig("club", "Club", "https://example.com/calendar"))
    result = await source.collect(
        SourceContext(Fetcher(), None, Settings(cache_dir=tmp_path), date(2026, 10, 19))
    )
    assert len(result.candidates) == 2
    assert all(c.registration_url is None for c in result.candidates)


def test_cutover_lock_cannot_recreate_live_directory(tmp_path, monkeypatch):
    import os
    import pytest
    from ca_hpde_tracker.clean_collect import activate_clean_state
    from ca_hpde_tracker.cache import refresh_lock

    live = tmp_path / "live"
    live.mkdir()
    (live / "old").write_text("old")
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    (fresh / "new").write_text("new")
    archive = tmp_path / "archive"
    replace = os.replace

    def intercepted(source, target):
        replace(source, target)
        if source == live and target == archive:
            with pytest.raises(RuntimeError):
                with refresh_lock(live):
                    pass
            assert not live.exists()

    monkeypatch.setattr(os, "replace", intercepted)
    activate_clean_state(live, fresh, archive)
    assert (live / "new").exists()


async def test_enrichment_reads_organizer_details_not_payment_provider(event_factory):
    from ca_hpde_tracker.enrichment import collect_rule_documents
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.config import Settings

    class Fetcher:
        allowed_hosts = {"example.com"}

        async def fetch(self, url, **kwargs):
            assert url == "https://example.com/event"
            return FetchDocument(url=url, content=b"Published driver registration fee: $325")

    event = event_factory(
        details_url="https://example.com/event", registration_url="https://www.paypal.com/checkout"
    )
    docs, _ = await collect_rule_documents(event, Fetcher(), Settings(), refresh=False)
    assert docs[0].url == "https://example.com/event"
