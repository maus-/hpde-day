def test_official_calendar_does_not_turn_time_trial_into_hpde():
    from ca_hpde_tracker.sources.official import OrganizerSource, OrganizerConfig
    from ca_hpde_tracker.fetch import FetchDocument

    source = OrganizerSource(
        OrganizerConfig("poc", "Porsche Owners Club", "https://example.com/pds")
    )
    doc = FetchDocument(
        url=source.start_url,
        content=b"""<script type="application/ld+json">{"@type":"Event","name":"Cup Race and Time Trial","description":"Licensed racers only","startDate":"2026-11-07","location":{"name":"Buttonwillow Classic"}}</script>""",
    )
    assert not source.parse_document(doc).candidates


def test_race_only_title_is_not_public_hpde_but_mixed_program_is(event_factory):
    from ca_hpde_tracker.curation import exclusion_reason

    assert exclusion_reason(event_factory(title="POC Cup Racing and Time Trial"))
    assert exclusion_reason(event_factory(title="HPDE and Time Trial Weekend")) is None


def test_cancelled_title_propagates_to_calendar_state(candidate_factory):
    from datetime import date
    from ca_hpde_tracker.normalize import normalize

    event = normalize(
        candidate_factory(title="Track Night at Buttonwillow - CANCELLED"), today=date(2026, 10, 19)
    )
    assert event.cancelled
