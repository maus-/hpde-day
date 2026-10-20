def test_official_product_catalog_supplies_missing_event_links():
    from ca_hpde_tracker.sources.socal_drivers_club import SoCalDriversClub
    from ca_hpde_tracker.fetch import FetchDocument

    doc = FetchDocument(
        url="https://www.socaldriversclub.com/event-registration",
        content=b"""<a href="/event-registration/p/circuit-nov29">Buttonwillow Circuit - Special Session Event 11/29/26 [Sunday] $325</a><a href="/event-registration/p/garage">Buttonwillow Garage Rental 11/29/26 $100</a>""",
    )
    result = SoCalDriversClub().parse_document(doc)
    assert len(result.candidates) == 1
    assert (
        result.candidates[0].registration_url
        == "https://www.socaldriversclub.com/event-registration/p/circuit-nov29"
    )
