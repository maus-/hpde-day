"""Money meaning is established by labels and scope, never magnitude."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import Field

from .models import Contract, FactEvidence


class MoneyObservation(Contract):
    amount: Decimal = Field(ge=0)
    currency: str = "USD"
    category: Literal[
        "driver_entry",
        "passenger",
        "coaching_addon",
        "rental_garage",
        "deposit",
        "discount",
        "vehicle_value",
        "other",
        "unclear",
    ] = "unclear"
    basis: Literal["day", "weekend", "event", "session", "unknown"] = "unknown"
    conditions: str = ""
    extra_fees: str = ""
    package_id: str = ""
    evidence: list[FactEvidence] = Field(default_factory=list)
    accepted: bool = False
    is_floor: bool = False


class PriceProjection(Contract):
    amount: Decimal | None = None
    basis: str = ""
    conditions: str = ""
    offers: list[MoneyObservation] = Field(default_factory=list)
    reason: str = "not_published"
    is_floor: bool = False


def extract_money(text: str, url: str) -> list[MoneyObservation]:
    offers = []
    for match in re.finditer(r"\$\s*(\d[\d,]*(?:\.\d{2})?)", text):
        # A label from a different sentence or previous price does not apply.
        before = text[max(0, match.start() - 120) : match.start()]
        before = re.split(r"[.!?\n]|\$\s*\d[\d,]*(?:\.\d{2})?", before)[-1]
        after = text[match.end() : match.end() + 90]
        after = re.split(r"[.!?\n]|\$", after)[0]
        context = (before + " $" + match[1] + after).strip()
        lower = context.lower()
        category = "unclear"
        for pattern, label in [
            (r"\boff\b|discount|coupon", "discount"),
            (r"msrp|vehicle.{0,20}value|modification budget", "vehicle_value"),
            (r"passenger|spectator", "passenger"),
            (r"deposit", "deposit"),
            (r"coach|instructor", "coaching_addon"),
            (r"rental|garage|transponder", "rental_garage"),
        ]:
            if re.search(pattern, lower):
                category = label
                break
        if category == "unclear" and re.search(
            r"driver (?:entry|registration)|entry (?:fee|price)|registration (?:fee|price)|starting at",
            lower,
        ):
            category = "driver_entry"
        basis = (
            "weekend"
            if re.search(r"per weekend|/weekend|two[- ]day|2[- ]day", lower)
            else "day"
            if re.search(r"per day|/day|single[- ]day", lower)
            else "session"
            if "per session" in lower
            else "unknown"
        )
        conditions = "Member rate" if re.search(r"\bmember", lower) else ""
        offers.append(
            MoneyObservation.model_validate(
                dict(
                    amount=Decimal(match[1].replace(",", "")),
                    category=category,
                    basis=basis,
                    conditions=conditions,
                    evidence=[FactEvidence(url=url, quote=context)],
                    accepted=category != "unclear",
                    is_floor=bool(re.search(r"starting at|from\s*\$", lower)),
                )
            )
        )
    return offers


def project_entry_price(offers) -> PriceProjection:
    accepted = [
        o for o in offers if o.accepted and o.category == "driver_entry" and o.currency == "USD"
    ]
    keys = {(o.amount, o.basis, o.conditions, o.package_id) for o in accepted}
    if len(keys) != 1:
        return PriceProjection(
            offers=accepted, reason="incomparable_options" if accepted else "not_published"
        )
    first = accepted[0]
    return PriceProjection(
        amount=first.amount,
        basis=first.basis,
        conditions=first.conditions,
        offers=accepted,
        reason="driver_entry",
        is_floor=any(o.is_floor for o in accepted),
    )


def supported_price(amount, text, url):
    """Boundary guard for old adapters until their raw proposal is enriched."""
    matches = [
        o
        for o in extract_money(text, url)
        if o.amount == amount and o.category == "driver_entry" and o.accepted
    ]
    return project_entry_price(matches)
