from datetime import date


def test_spelled_threshold_survives_quote_validation(event_factory):
    from ca_hpde_tracker.models import DrivingGroup, DriverRequirement, Evidence
    from ca_hpde_tracker.fetch import FetchDocument
    from ca_hpde_tracker.extraction.documents import prepare_document
    from ca_hpde_tracker.extraction.schemas import ExtractionContext
    from ca_hpde_tracker.extraction.rules import validate_group

    text = "Green drivers must have at least four track days."
    url = "https://example.com/event"
    doc = prepare_document(
        FetchDocument(url=url, content=text.encode()),
        ExtractionContext(source_id="test", document_url=url, observed_date=date(2026, 10, 19)),
    )
    group = DrivingGroup(
        name="Green",
        requirements=[
            DriverRequirement(kind="minimum_track_days", text=text, minimum_track_days=4)
        ],
        evidence=[Evidence(field=f, source_url=url, quote=text) for f in ["name", "requirements"]],
    )
    checked, warnings = validate_group(group, {url: doc}, event_factory())
    assert checked.requirements[0].minimum_track_days == 4
