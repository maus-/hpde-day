import pytest


@pytest.mark.parametrize(
    "name,config,layout,region",
    [
        ("Buttonwillow", "13CW", "buttonwillow-classic", "SoCal"),
        ("Buttonwillow The Circuit", None, "buttonwillow-circuit", "SoCal"),
        ("Big Willow", None, "willow-big", "SoCal"),
        ("Streets of Willow", "CW", "willow-streets", "SoCal"),
        ("Chuckwalla", "CCW", "chuckwalla", "SoCal"),
        ("Laguna Seca", None, "laguna", "NorCal"),
        ("Sonoma Raceway", None, "sonoma", "NorCal"),
        ("Thunderhill", "3-Mile East", "thunderhill-east", "NorCal"),
        ("Thunderhill West", None, "thunderhill-west", "NorCal"),
        ("Thunderhill 5 mile", None, "thunderhill-five", "NorCal"),
    ],
)
def test_layouts(name, config, layout, region):
    from ca_hpde_tracker.venues import match_venue

    result = match_venue(name, config)
    assert result.layout_id == layout
    assert result.region == region


def test_missing_layout_not_defaulted():
    from ca_hpde_tracker.venues import match_venue

    assert match_venue("Buttonwillow", None).layout_id is None
    assert match_venue("Thunderhill", None).layout_id is None
    assert match_venue("Auto Club Speedway", None) is None
