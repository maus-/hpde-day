def test_instruction_only_fee_is_not_entry_but_included_instruction_is():
    from ca_hpde_tracker.facts.prices import extract_money, project_entry_price

    assert (
        project_entry_price(extract_money("Instruction: $190", "https://example.com/")).amount
        is None
    )
    assert (
        project_entry_price(
            extract_money(
                "Driver entry includes classroom instruction: $400", "https://example.com/"
            )
        ).amount
        == 400
    )


async def test_llm_cannot_promote_instruction_only_fee(tmp_path, event_factory):
    from types import SimpleNamespace
    from ca_hpde_tracker.records import extract_record, EventRecord, EntryFee
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.extraction.openai import Extractor

    url = "https://example.com/event"
    quote = "Instruction: $190"

    class Client:
        @property
        def responses(self):
            return self

        async def parse(self, **kwargs):
            return SimpleNamespace(
                status="completed",
                usage=None,
                output_parsed=EventRecord(fees=[EntryFee(amount=190, quote=quote, source_url=url)]),
            )

    result = await extract_record(
        event_factory(),
        [FetchDocument(url=url, content=quote.encode())],
        extractor=Extractor(Settings(openai_key="test"), Cache(tmp_path), client=Client()),
    )
    assert result["fees"] == []
