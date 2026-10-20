def test_calendar_image_summary_does_not_duplicate_registration(event_factory):
    from ca_hpde_tracker.curation import consolidate_roster

    summary = event_factory(registration_url=None, layout_id=None)
    actual = event_factory(
        registration_url="https://example.com/register", layout_id="thunderhill-east"
    )
    assert consolidate_roster([summary, actual]) == [actual]
    different = event_factory(registration_url=None, layout_id="thunderhill-west")
    assert consolidate_roster([different, actual]) == [different, actual]
