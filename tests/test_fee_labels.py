import pytest


@pytest.mark.parametrize(
    "basis,condition,expected",
    [
        ("per driver, one day", "", "day"),
        ("Registration price; day or weekend basis not stated", "", "unknown"),
        ("event entry, non-PCA member", "Non-member", "event"),
        ("driver entry; early-bird price", "Early bird", "unknown"),
    ],
)
def test_fee_basis_is_short_without_losing_conditions(basis, condition, expected):
    from ca_hpde_tracker.records import EntryFee

    fee = EntryFee(
        amount=300, basis=basis, quote="Registration $300", source_url="https://example.com/"
    )
    assert fee.basis == expected
    if condition:
        assert condition in fee.conditions
