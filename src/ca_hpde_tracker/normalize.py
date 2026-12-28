import hashlib
import re
from datetime import date

from .models import CandidateEvent, Event, ReviewItem
from .sources.base import parse_dates
from .venues import match_venue
from .facts.prices import supported_price, project_entry_price
from .facts.models import ResolvedEventFacts, ResolvedFact
from .curation import exclusion_reason


def organizer_name(value: str) -> str:
    value = " ".join(value.split())
    for pattern, name in [
        (r"hooked.?on.?driving|\bhod\b", "Hooked On Driving"),
        (r"speed\s*sf", "SpeedSF"),
        (r"speed ventures", "Speed Ventures"),
        (r"speed district", "Speed District"),
        (r"so\s*cal drivers|^sdc$", "SoCal Drivers Club"),
        (r"porsche owners club|\bpoc\b", "Porsche Owners Club"),
        (r"track night in america", "SCCA Track Night in America"),
    ]:
        if re.search(pattern, value, re.I):
            return name
    if re.search(r"\bpca\b|porsche club of america", value, re.I):
        for chapter in (
            "Orange Coast",
            "Los Angeles",
            "San Diego",
            "Santa Barbara",
            "Central Coast",
            "Golden Gate",
            "Diablo",
        ):
            if chapter.lower() in value.lower():
                return f"PCA - {chapter}"
    return value


def normalize(candidate: CandidateEvent, *, today: date) -> Event | ReviewItem:
    try:
        kind = candidate.event_type.lower()
        if "motorcycle" in kind or not re.search(
            r"hpde|open track|track day|driver.?s? (?:school|ed|clinic)", kind
        ):
            raise ValueError("Unsupported or ambiguous event type")
        venue = match_venue(candidate.venue, candidate.track_config)
        if venue is None:
            raise ValueError("Venue outside the listed West Coast road courses")
        start, end = parse_dates(candidate.start_date)
        if candidate.end_date:
            end = parse_dates(candidate.end_date)[1]
        data = candidate.model_dump(
            exclude={
                "source_id",
                "source_event_id",
                "venue",
                "event_type",
                "start_date",
                "end_date",
            }
        )
        layout = venue.layout_id
        config = venue.track_config
        if "thunderhill" in candidate.venue.lower() and re.search(
            r"3\s*(?:mile)?\s*(?:&|and|/)\s*5", candidate.venue, re.I
        ):
            layout, config = None, None
            data["notes"] += " Multiple Thunderhill layouts listed; per-day layout unconfirmed."
        organizer = organizer_name(candidate.organizer)
        data["organizer"] = organizer
        data["track_config"] = config
        if candidate.price_usd is not None:
            text = " ".join(e.quote or "" for e in candidate.evidence if e.field == "price_usd")
            price = (
                project_entry_price(candidate.money_observations)
                if candidate.money_observations
                else supported_price(
                    candidate.price_usd,
                    text,
                    candidate.details_url or candidate.registration_url or "https://example.com/",
                )
            )
            data["price_usd"] = price.amount
            data["price_notes"] = price.basis if price.amount is not None else ""
        else:
            price = project_entry_price(candidate.money_observations)
        identity = (
            candidate.source_event_id
            or candidate.registration_url
            or f"{organizer}|{venue.track_canonical}|{layout}|{candidate.title}"
        )
        identity += f"|{start}|{end}"
        key = candidate.source_id + ":" + hashlib.sha256(identity.encode()).hexdigest()[:24]
        event = Event(
            **data,
            facts=ResolvedEventFacts(
                fields={
                    "price": ResolvedFact(
                        state="published",
                        value={
                            "amount": str(price.amount),
                            "basis": price.basis,
                            "conditions": price.conditions,
                            "is_floor": price.is_floor,
                        },
                        provenance=[e for m in price.offers for e in m.evidence],
                        checked_at=candidate.observed_at,
                    )
                }
                if price.amount is not None
                else {"price": ResolvedFact(reason="needs_semantic_check")}
            ),
            start_date=date.fromisoformat(start),
            end_date=date.fromisoformat(end),
            track_canonical=venue.track_canonical,
            layout_id=layout,
            region=venue.region,
            observation_keys=[key],
            source_ids=[candidate.source_id],
            porsche_specific=bool(re.search(r"\bpca\b|porsche owners club", organizer, re.I)),
        )
        reason = exclusion_reason(event)
        if reason:
            raise ValueError(reason)
        return event
    except (ValueError, TypeError) as exc:
        return ReviewItem(
            source_url=candidate.details_url or candidate.registration_url or "",
            reason="normalization",
            explanation=str(exc),
            candidate=candidate.model_dump(mode="json"),
        )
