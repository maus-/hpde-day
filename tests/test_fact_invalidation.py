def test_changed_listing_invalidates_only_its_fact(tmp_path, event_factory):
    from ca_hpde_tracker.cache import Cache
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.facts.models import FactEvidence, ResolvedFact, ResolvedEventFacts
    from ca_hpde_tracker.facts.resolve import invalidate_document_facts

    cache = Cache(tmp_path)
    cache.put_document(FetchDocument(url="https://example.com/listing", content=b"new price"))
    event = event_factory(
        facts=ResolvedEventFacts(
            fields={
                "price": ResolvedFact(
                    state="published",
                    value={"amount": "300"},
                    provenance=[
                        FactEvidence(
                            url="https://example.com/listing", quote="$300", content_hash="old"
                        )
                    ],
                ),
                "sound": ResolvedFact(state="published", value=105),
            }
        )
    )
    invalidate_document_facts(event, cache)
    assert event.facts.fields["price"].state == "not_processed"
    assert event.facts.fields["sound"].value == 105
