def test_charitable_contribution_is_detail_not_second_entry_option(event_factory):
    from ca_hpde_tracker.records import apply_record
    from ca_hpde_tracker.rules import event_fingerprint

    event = event_factory()
    record = {
        "event_context": event_fingerprint(event),
        "summary": "Charity driving event",
        "fees": [
            {
                "amount": "500",
                "basis": "driver entry fee; full day",
                "conditions": "",
                "quote": "Driver entry fee $500",
                "source_url": "https://example.com/",
                "is_floor": False,
            },
            {
                "amount": "500",
                "basis": "minimum required contribution",
                "conditions": "",
                "quote": "Minimum required contribution: $500",
                "source_url": "https://example.com/",
                "is_floor": False,
            },
        ],
        "groups": [],
        "useful_details": [],
        "documents": {"https://example.com/": "hash"},
        "checked_at": "2026-10-19T00:00:00+00:00",
    }
    apply_record(event, record)
    assert len(event.entry_options) == 1
    assert event.price_usd == 500
    assert any(
        "contribution" in detail.lower() and "$500" in detail for detail in event.useful_details
    )
