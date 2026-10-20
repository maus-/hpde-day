"""Presentation compression never participates in filtering or identity."""

from collections import Counter
from decimal import Decimal

from .rules import POINT_BY_LABELS, ZONE_LABELS


def compact_date(event):
    start, end = event.start_date, event.end_date
    if start == end:
        return f"{start:%b} {start.day}"
    if start.year != end.year:
        return f"{start:%b} {start.day}, {start.year} – {end:%b} {end.day}, {end.year}"
    if start.month == end.month:
        return f"{start:%b} {start.day}–{end.day}"
    return f"{start:%b} {start.day} – {end:%b} {end.day}"


def summarize_group_facts(groups):
    counts: Counter[str] = Counter()
    for group in groups:
        if group.point_by != "unknown":
            counts[POINT_BY_LABELS[group.point_by]] += 1
        if group.passing_zones != "unknown":
            counts[ZONE_LABELS[group.passing_zones].capitalize()] += 1
    return [
        f"{fact} · {count} group" + ("s" if count != 1 else "") for fact, count in counts.items()
    ]


def project_event(event, facts, *, today):
    price = facts.fields.get("price")
    value = price.value if price and price.state == "published" else None
    amount = (
        Decimal(str(value["amount"]))
        if isinstance(value, dict) and value.get("amount") is not None
        else None
    )
    basis = value.get("basis", "unknown") if isinstance(value, dict) else "unknown"
    display = (
        f"${amount:,.0f}"
        if amount is not None and amount == amount.to_integral_value()
        else f"${amount:,.2f}"
        if amount is not None
        else "—"
    )
    if amount is not None and basis not in {"", "unknown"}:
        display += (" " if basis.lower().startswith("per ") else " / ") + basis
    if amount is not None and isinstance(value, dict) and value.get("is_floor"):
        display = "From " + display
    if isinstance(value, dict) and value.get("conditions"):
        display += " · " + value["conditions"]
    if amount is None and event.entry_options:
        options = []
        for fee in event.entry_options:
            amount_text = f"${Decimal(str(fee['amount'])):,.0f}"
            if fee.get("is_floor"):
                amount_text = "From " + amount_text
            basis = fee.get("basis", "")
            options.append(
                amount_text
                + ((" / " + basis) if basis not in {"", "unknown"} else "")
                + (" · " + fee["conditions"] if fee.get("conditions") else "")
            )
        display = " · ".join(dict.fromkeys(options))
    return {
        "date_label": compact_date(event),
        "day_label": event.day_label,
        "price_display": display,
        "price_sort": str(amount) if amount is not None else None,
        "price_reason": price.reason if price else "not_processed",
        "status_display": event.registration_status
        if event.registration_status != "Unknown"
        else "—",
        "sound_display": str(event.sound_limit_db) + " dB"
        if event.sound_limit_db is not None
        else "—",
        "groups": [g.model_dump(mode="json") for g in event.rules.groups],
        "rules_summary": summarize_group_facts(event.rules.groups),
        "conflicting": bool(event.conflicts),
        "stale": event.stale,
    }
