from collections.abc import Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field

from .models import Event, Model, ReviewItem


class ReconciliationResult(Model):
    events: list[Event]
    mappings: dict[str, str] = Field(default_factory=dict)
    reviews: list[ReviewItem] = Field(default_factory=list)


def registration_key(url: str | None) -> str | None:
    if not url:
        return None
    p = urlsplit(url)
    host = p.hostname or ""
    if host.endswith(".motorsportreg.com") or host == "motorsportreg.com":
        host = "motorsportreg.com"
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")]
    return urlunsplit(("https", host, p.path.rstrip("/"), urlencode(sorted(query)), ""))


def same_event(a: Event, b: Event) -> bool:
    if set(a.observation_keys) & set(b.observation_keys):
        return True
    if (a.start_date, a.end_date, a.track_canonical) != (
        b.start_date,
        b.end_date,
        b.track_canonical,
    ):
        return False
    if a.layout_id and b.layout_id and a.layout_id != b.layout_id:
        return False
    if a.registration_url and b.registration_url:
        if registration_key(a.registration_url) == registration_key(b.registration_url):
            return True
        # Directory summaries and direct organizer pages use different URLs.
        # Distinct registrations from the same source must remain separate.
        if not a.source_ids or not b.source_ids or set(a.source_ids) & set(b.source_ids):
            return False
    return bool(
        a.layout_id
        and a.layout_id == b.layout_id
        and a.organizer == b.organizer
        and (a.price_usd is None or b.price_usd is None or a.price_usd == b.price_usd)
    )


def reconcile(existing: Sequence[Event], incoming: Sequence[Event]) -> ReconciliationResult:
    def established(event):
        return {
            e.event_id for e in existing if set(e.observation_keys) & set(event.observation_keys)
        }

    groups: list[list[Event]] = []
    for event in incoming:
        group = next(
            (
                g
                for g in groups
                if any(
                    same_event(e, event)
                    and not (
                        established(e)
                        and established(event)
                        and established(e).isdisjoint(established(event))
                    )
                    for e in g
                )
            ),
            None,
        )
        if group is None:
            groups.append([event])
        else:
            group.append(event)
    result = ReconciliationResult(events=[])
    for group in groups:
        group.sort(key=lambda e: (not e.stale, e.authority, e.observed_at), reverse=True)
        winner = group[0].model_copy(deep=True)
        old = next((e for e in existing if any(same_event(e, n) for n in group)), None)
        if old:
            winner.event_id = old.event_id
        winner.source_ids = sorted({s for e in group for s in e.source_ids})
        winner.observation_keys = sorted({s for e in group for s in e.observation_keys})
        winner.evidence = [item for e in group for item in e.evidence]
        winner.stale = all(e.stale for e in group)
        winner.unconfirmed = False
        for field in [
            "price_usd",
            "sound_limit_db",
            "registration_status",
        ]:
            known = [e for e in group if getattr(e, field) not in (None, "Unknown")]
            if not known:
                continue
            best = known[0]
            peers = [e for e in known if e.authority == best.authority and e.stale == best.stale]
            values = {getattr(e, field) for e in peers}
            if len(values) > 1:
                setattr(winner, field, "Unknown" if field == "registration_status" else None)
                winner.conflicts.append(
                    f"Conflicting {field}: {', '.join(sorted(map(str, values)))}"
                )
            else:
                setattr(winner, field, getattr(best, field))
        winner.notes = " | ".join(dict.fromkeys(e.notes for e in group if e.notes))
        winner.group_availability = " | ".join(
            dict.fromkeys(e.group_availability for e in group if e.group_availability)
        )
        result.events.append(winner)
        result.mappings.update({key: winner.event_id for key in winner.observation_keys})
        for conflict in winner.conflicts:
            result.reviews.append(
                ReviewItem(
                    source_url=winner.details_url or "",
                    reason="source_conflict",
                    explanation=conflict,
                    candidate={"event_id": winner.event_id},
                )
            )
    return result
