def test_cross_source_identity_and_conflicts(event_factory):
    from ca_hpde_tracker.reconcile import reconcile

    a = event_factory(
        registration_url="https://hookedondriving.motorsportreg.com/events/example-123?utm_source=x",
        observation_keys=["hod:1"],
        source_ids=["hod"],
        sound_limit_db=90,
    )
    b = event_factory(
        registration_url="https://www.motorsportreg.com/events/example-123",
        observation_keys=["msr:2"],
        source_ids=["msr"],
        sound_limit_db=105,
    )
    result = reconcile([], [a, b])
    assert len(result.events) == 1
    merged = result.events[0]
    assert merged.sound_limit_db is None
    assert merged.conflicts
    changed = a.model_copy(update={"title": "Updated", "price_usd": 350})
    refreshed = reconcile(result.events, [changed])
    assert refreshed.events[0].event_id == merged.event_id


def test_different_layout_and_packages_remain_distinct(event_factory):
    from ca_hpde_tracker.reconcile import reconcile

    a = event_factory(layout_id="thunderhill-east", registration_url="https://example.com/east")
    b = event_factory(layout_id="thunderhill-west", registration_url="https://example.com/west")
    c = event_factory(layout_id=None, registration_url="https://example.com/unknown")
    assert len(reconcile([], [a, b, c]).events) == 3


def test_matching_direct_and_directory_listing(event_factory):
    from ca_hpde_tracker.reconcile import reconcile

    a = event_factory(
        registration_url="https://example.com/direct", source_ids=["direct"], price_usd=300
    )
    a.price_notes = "Published starting/base price; confirm package."
    b = event_factory(
        registration_url="https://www.motorsportreg.com/events/example",
        source_ids=["motorsportreg"],
    )
    assert len(reconcile([], [a, b]).events) == 1
    different_package = b.model_copy(
        update={"price_usd": 600, "price_notes": "Weekend premium package"}
    )
    assert len(reconcile([], [a, different_package]).events) == 2
