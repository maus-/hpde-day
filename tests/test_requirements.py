import pytest


@pytest.mark.parametrize(
    "text,comparison,value",
    [
        ("at least four track days", "gte", 4),
        ("more than four track days", "gt", 4),
        ("minimum of twenty-one track days", "gte", 21),
        ("recommended: ten track days", None, None),
    ],
)
def test_threshold_words_and_modality(text, comparison, value):
    from ca_hpde_tracker.facts.requirements import parse_track_day_threshold

    result = parse_track_day_threshold(text)
    assert ((result.comparator, result.value) if result else (None, None)) == (comparison, value)


def test_solo_condition_retained():
    from ca_hpde_tracker.facts.requirements import normalize_requirement

    result = normalize_requirement("solo_signoff", "Instructor sign-off required to drive solo")
    assert result.condition == "to drive solo"
