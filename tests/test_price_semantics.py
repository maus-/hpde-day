from decimal import Decimal

import pytest


@pytest.mark.parametrize(
    "text,amount",
    [
        ("Passenger Fee: $25 BEFORE 10 AM / $35 AFTER", None),
        ("vehicles with base MSRP greater than $50,000 are not permitted", None),
        ('"75" for $75 off first 20 people only!', None),
        ("Driver entry: $75 per day", Decimal("75")),
        ("Driver registration: $5000 per weekend", Decimal("5000")),
        ("Optional coaching: $100. Driver entry: $300 per day", Decimal("300")),
        ("Deposit $50, remaining balance due at track", None),
    ],
)
def test_semantic_price(text, amount):
    from ca_hpde_tracker.facts.prices import extract_money, project_entry_price

    result = project_entry_price(extract_money(text, "https://example.com/event"))
    assert result.amount == amount


def test_incomparable_packages_do_not_choose_cheapest():
    from ca_hpde_tracker.facts.prices import extract_money, project_entry_price

    offers = extract_money(
        "Driver entry: $300 per day. Driver entry: $500 per weekend.", "https://example.com/"
    )
    result = project_entry_price(offers)
    assert result.amount is None
    assert len(result.offers) == 2


def test_label_does_not_publish_adjacent_discount():
    from ca_hpde_tracker.facts.prices import extract_money, project_entry_price

    assert (
        project_entry_price(
            extract_money(
                "Driver entry information. Discount code: $75 off.", "https://example.com/"
            )
        ).amount
        is None
    )
