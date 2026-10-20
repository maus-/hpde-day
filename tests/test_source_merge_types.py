from datetime import date


async def test_detail_merge_preserves_typed_money(tmp_path, candidate_factory):
    from ca_hpde_tracker.sources.base import Source, SourceContext
    from ca_hpde_tracker.extraction.schemas import ExtractionResult
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.facts.prices import MoneyObservation, project_entry_price
    from ca_hpde_tracker.config import Settings

    class Fetcher:
        async def fetch(self, url, **kwargs):
            return FetchDocument(url=url, content=b"event")

    class One(Source):
        source_id = "one"
        start_url = "https://example.com/listing"

        def parse_document(self, doc):
            candidate = candidate_factory(
                registration_url="https://example.com/detail",
                price_usd=300,
                money_observations=[
                    MoneyObservation(amount=300, category="driver_entry", accepted=True)
                ],
            )
            return ExtractionResult(candidates=[candidate], complete=True)

    result = await One().collect(
        SourceContext(Fetcher(), None, Settings(cache_dir=tmp_path), date(2026, 10, 19))
    )
    assert project_entry_price(result.candidates[0].money_observations).amount == 300
