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


@pytest.mark.parametrize(
    "name,track,region,state,layout",
    [
        ("Pacific Raceways", "Pacific Raceways", "Northwest", "WA", "pacific"),
        (
            "Ridge Motorsports Park, Road Course",
            "The Ridge Motorsports Park",
            "Northwest",
            "WA",
            "ridge",
        ),
        ("Qlispé Raceway Park", "Qlispé Raceway Park", "Northwest", "WA", "qlispe"),
        ("Portland Int'l Raceway", "Portland International Raceway", "Northwest", "OR", "portland"),
        ("Oregon Raceway Park", "Oregon Raceway Park", "Northwest", "OR", "oregon"),
        (
            "Las Vegas Motor Speedway - ORC",
            "Las Vegas Motor Speedway",
            "Southwest",
            "NV",
            "lvms-outside",
        ),
        ("Las Vegas Motor Speedway", "Las Vegas Motor Speedway", "Southwest", "NV", None),
        (
            "SPRING MOUNTAIN - WEST",
            "Spring Mountain Motor Resort",
            "Southwest",
            "NV",
            "spring-mountain",
        ),
        ("Podium Club at Attesa", "Podium Club at Attesa", "Southwest", "AZ", "podium"),
        ("Inde Motorsports Ranch", "Inde Motorsports Ranch", "Southwest", "AZ", "inde"),
        (
            "Firebird Raceway FIREBIRD WEST",
            "Firebird Motorsports Park",
            "Southwest",
            "AZ",
            "firebird-west",
        ),
        ("Wild Horse Pass Raceway", "Firebird Motorsports Park", "Southwest", "AZ", None),
        ("Radford Racing", "Radford Racing School", "Southwest", "AZ", "radford"),
    ],
)
def test_western_venues(name, track, region, state, layout):
    from ca_hpde_tracker.venues import match_venue

    result = match_venue(name)
    assert (result.track_canonical, result.region, result.state) == (track, region, state)
    assert result.layout_id == layout
    # The page looks a venue up again by its canonical name.
    assert match_venue(result.track_canonical).track_canonical == track


@pytest.mark.parametrize(
    "name",
    [
        "Willows, CA",  # Thunderhill's town is not Willow Springs
        "Old Bridge Township Raceway Park",  # not The Ridge
        "Atlanta Motorsports Park",
        "Portland, OR",
        "Las Vegas",
    ],
)
def test_place_names_are_not_venues(name):
    from ca_hpde_tracker.venues import match_venue

    assert match_venue(name) is None


def test_every_region_has_a_filter_and_every_venue_a_state():
    from ca_hpde_tracker.filters import FilterSpec
    from ca_hpde_tracker.venues import CATALOG, REGIONS, STATES

    assert {v.region for v in CATALOG.values()} == set(REGIONS.values())
    assert {v.state for v in CATALOG.values()} == set(STATES)
    for key in REGIONS:
        assert FilterSpec(region=key).region == key
