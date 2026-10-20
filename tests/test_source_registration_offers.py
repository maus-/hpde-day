from datetime import date


def test_ticket_rows_keep_packages_instead_of_json_minimum(event_factory):
    from ca_hpde_tracker.records import labeled_entry_options
    from ca_hpde_tracker.fetch import FetchDocument

    html = b"""<h1>Buttonwillow track day</h1><table><tr class="tckt-slctr-tbl-tr"><td class="tckt-slctr-tbl-td-name"><strong>Both Days - Full Throttle Entry</strong></td><td class="tckt-slctr-tbl-td-price">$850.00 USD</td></tr><tr class="tckt-slctr-tbl-tr"><td class="tckt-slctr-tbl-td-name"><strong>Saturday - Full Day Entry</strong></td><td class="tckt-slctr-tbl-td-price">$425.00 USD</td></tr><tr class="tckt-slctr-tbl-tr"><td class="tckt-slctr-tbl-td-name"><strong>Saturday - Half Day Entry</strong></td><td class="tckt-slctr-tbl-td-price">$300.00 USD</td></tr></table>"""
    event = event_factory(organizer="Speed District")
    offers = labeled_entry_options(
        event, FetchDocument(url="https://speeddistrict.com/eventz/example/", content=html)
    )
    assert [(o["amount"], o["basis"]) for o in offers] == [
        ("850.00", "weekend"),
        ("425.00", "day"),
        ("300.00", "half day"),
    ]


def test_squarespace_effective_sale_price_not_original(event_factory):
    from ca_hpde_tracker.records import labeled_entry_options
    from ca_hpde_tracker.fetch import FetchDocument

    event = event_factory(
        organizer="SoCal Drivers Club", start_date=date(2026, 12, 4), end_date=date(2026, 12, 4)
    )
    html = b"""<script type="application/ld+json">{"@type":"Product","name":"Chuckwalla CW 12/4/26 [Friday]","offers":{"price":400,"priceCurrency":"USD","availability":"InStock"}}</script>Sale Price: $400.00 Original Price: $475.00"""
    offers = labeled_entry_options(
        event,
        FetchDocument(
            url="https://www.socaldriversclub.com/event-registration/p/chuckwalla/", content=html
        ),
    )
    assert [o["amount"] for o in offers] == ["400"]
