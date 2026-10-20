from datetime import date
from io import BytesIO
from types import SimpleNamespace

from PIL import Image
import pytest


def test_image_preparation_retains_locator():
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext
    from ca_hpde_tracker.fetch import FetchDocument

    buf = BytesIO()
    Image.new("RGB", (3000, 1000)).save(buf, format="PNG")
    prepared = prepare_document(
        FetchDocument(
            url="https://example.com/calendar.png", mime="image/png", content=buf.getvalue()
        ),
        ExtractionContext(
            source_id="test",
            document_url="https://example.com/calendar.png",
            observed_date=date(2026, 10, 19),
        ),
    )
    assert len(prepared.images) == 1
    assert prepared.images[0].locator == "https://example.com/calendar.png"
    assert prepared.images[0].width == 2048


async def test_extraction_cache_evidence_and_budget(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext, ExtractionPayload
    from ca_hpde_tracker.fetch import FetchDocument

    text = "November 7, 2026 HPDE at Buttonwillow Classic. Novice classroom coaching included."
    raw = dict(
        source_id="test",
        title="HPDE",
        organizer="Test",
        start_date="2026-11-07",
        venue="Buttonwillow Classic",
        event_type="HPDE",
        instruction_available=True,
        evidence=[
            dict(field=f, source_url="https://example.com/", quote=text)
            for f in ["start_date", "venue", "event_type", "instruction_available"]
        ],
    )

    class Client:
        def __init__(self):
            self.responses = self
            self.calls = 0

        async def parse(self, **kwargs):
            assert "tools" not in kwargs
            self.calls += 1
            return SimpleNamespace(
                status="completed",
                output_parsed=ExtractionPayload(events=[raw]),
                usage=SimpleNamespace(input_tokens=100, output_tokens=200),
            )

    client = Client()
    settings = Settings(openai_key="test", llm_max_calls=1)
    extractor = Extractor(settings, Cache(tmp_path), client=client)
    ctx = ExtractionContext(
        source_id="test", document_url="https://example.com/", observed_date=date(2026, 10, 19)
    )
    prepared = prepare_document(
        FetchDocument(url=ctx.document_url, content=text.encode(), mime="text/plain"), ctx
    )
    result = await extractor.extract(prepared, ctx)
    assert "instruction_available" not in result.candidates[0].model_dump()
    assert result.candidates[0].price_usd is None
    assert (await extractor.extract(prepared, ctx)).complete
    assert client.calls == 1
    ctx = ctx.model_copy(update={"document_url": "https://example.com/new"})
    assert not (await extractor.extract(prepared, ctx)).complete
    assert client.calls == 1


async def test_missing_key_and_fake_evidence(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext, ExtractionPayload
    from ca_hpde_tracker.fetch import FetchDocument

    ctx = ExtractionContext(
        source_id="test", document_url="https://example.com/", observed_date=date(2026, 10, 19)
    )
    doc = prepare_document(FetchDocument(url=ctx.document_url, content=b"No dates published"), ctx)
    assert not (await Extractor(Settings(), Cache(tmp_path)).extract(doc, ctx)).complete

    class BadClient:
        @property
        def responses(self):
            return self

        async def parse(self, **kwargs):
            return SimpleNamespace(
                status="completed",
                usage=None,
                output_parsed=ExtractionPayload(
                    events=[
                        dict(
                            source_id="test",
                            title="HPDE",
                            organizer="Test",
                            start_date="2026-11-07",
                            venue="Laguna Seca",
                            event_type="HPDE",
                            evidence=[
                                dict(
                                    field="start_date",
                                    source_url=ctx.document_url,
                                    quote="invented date",
                                )
                            ],
                        )
                    ]
                ),
            )

    result = await Extractor(
        Settings(openai_key="test"), Cache(tmp_path), client=BadClient()
    ).extract(doc, ctx)
    assert result.candidates == []
    assert result.reviews
    assert not result.complete


def test_image_only_pdf_pages_keep_page_evidence():
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext
    from ca_hpde_tracker.fetch import FetchDocument

    buffer = BytesIO()
    Image.new("RGB", (320, 240), "white").save(buffer, format="PDF")
    ctx = ExtractionContext(
        source_id="test",
        document_url="https://example.com/calendar.pdf",
        observed_date=date(2026, 10, 19),
    )
    doc = prepare_document(
        FetchDocument(url=ctx.document_url, content=buffer.getvalue(), mime="application/pdf"), ctx
    )
    assert len(doc.images) == 1
    assert doc.images[0].page_number == 1
    assert doc.images[0].locator == ctx.document_url
    assert doc.images[0].data_url.startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize("mode", ["refused", "malformed"])
async def test_refusal_and_malformed_response_remain_partial(tmp_path, mode):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.schemas import ExtractionContext
    from ca_hpde_tracker.fetch import FetchDocument

    class Client:
        @property
        def responses(self):
            return self

        async def parse(self, **kwargs):
            return SimpleNamespace(
                status="completed", output_parsed=None if mode == "refused" else [], usage=None
            )

    ctx = ExtractionContext(
        source_id="test", document_url="https://example.com/", observed_date=date(2026, 10, 19)
    )
    doc = prepare_document(FetchDocument(url=ctx.document_url, content=b"Unknown schedule"), ctx)
    result = await Extractor(Settings(openai_key="test"), Cache(tmp_path), client=Client()).extract(
        doc, ctx
    )
    assert not result.complete
    assert not result.candidates
    assert result.warnings


async def test_multiple_flyer_events_keep_attributes_separate_and_ambiguous_year_review(tmp_path):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.config import Settings
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.openai import Extractor
    from ca_hpde_tracker.extraction.schemas import ExtractionContext, ExtractionPayload
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.normalize import normalize
    from ca_hpde_tracker.models import ReviewItem

    text = "November 7, 2026 Laguna Seca HPDE 105dB $300. January 3 Laguna Seca HPDE 92dB $400."
    ctx = ExtractionContext(
        source_id="test", document_url="https://example.com/", observed_date=date(2026, 10, 19)
    )
    rows = []
    for start, db, price, quote in [
        ("2026-11-07", 105, 300, text.split(". ")[0]),
        ("January 3", 92, 400, text.split(". ")[1]),
    ]:
        rows.append(
            dict(
                source_id="test",
                title="HPDE",
                organizer="Test",
                start_date=start,
                venue="Laguna Seca",
                event_type="HPDE",
                sound_limit_db=db,
                price_usd=price,
                evidence=[
                    dict(field=f, source_url=ctx.document_url, quote=quote)
                    for f in ["start_date", "venue", "event_type", "sound_limit_db", "price_usd"]
                ],
            )
        )

    class Client:
        @property
        def responses(self):
            return self

        async def parse(self, **kwargs):
            return SimpleNamespace(
                status="completed", output_parsed=ExtractionPayload(events=rows), usage=None
            )

    doc = prepare_document(FetchDocument(url=ctx.document_url, content=text.encode()), ctx)
    result = await Extractor(Settings(openai_key="test"), Cache(tmp_path), client=Client()).extract(
        doc, ctx
    )
    assert [(c.sound_limit_db, c.price_usd) for c in result.candidates] == [(105, 300), (92, 400)]
    assert isinstance(normalize(result.candidates[1], today=ctx.observed_date), ReviewItem)
