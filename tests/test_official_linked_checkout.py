from datetime import date


async def test_official_feature_page_checkout_is_followed(tmp_path):
    from ca_hpde_tracker.sources.official import OrganizerSource, OrganizerConfig
    from ca_hpde_tracker.sources.base import SourceContext
    from ca_hpde_tracker.extraction.schemas import ExtractionResult
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.fetch import FetchDocument

    root = "https://example.com/trackdays/"
    feature = "https://example.com/willow-springs-weekend-2026/"
    checkout = "https://club.motorsportreg.com/events/open-track"

    class Source(OrganizerSource):
        async def discover(self, doc, context):
            return ExtractionResult()

    class Fetcher:
        allowed_hosts = {"example.com", "club.motorsportreg.com", "www.motorsportreg.com"}

        async def fetch(self, url, **kwargs):
            pages = {
                root: f'<a href="{feature}">Willow Springs weekend 2026</a>',
                feature: f'<a href="{checkout}">Register</a>',
                checkout: '<h1>HPDE</h1><script type="application/ld+json">{"@type":"Event","name":"Open Track at Big Willow","startDate":"2026-11-21","endDate":"2026-11-22","location":{"name":"Big Willow"},"organizer":{"name":"Club"}}</script>',
            }
            return FetchDocument(url=url, content=pages[url].encode())

    source = Source(OrganizerConfig("club", "Club", root, ("club.motorsportreg.com",)))
    result = await source.collect(
        SourceContext(Fetcher(), None, Settings(cache_dir=tmp_path), date(2026, 10, 19))
    )
    assert len(result.candidates) == 1
    assert result.candidates[0].start_date == "2026-11-21"
