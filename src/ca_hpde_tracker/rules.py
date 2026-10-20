"""Human-readable rule facts and the context key for persisted enrichment."""

import hashlib
import json

from .models import DrivingGroup, Event, RulesReport

POINT_BY_LABELS = {
    "required": "Point-by required",
    "not_required": "Point-by not required",
    "unknown": "Point-by unverified",
}
ZONE_LABELS = {
    "straights": "straights only",
    "designated": "designated passing zones",
    "anywhere": "passing anywhere",
    "unknown": "passing areas unverified",
}
REQUIREMENT_LABELS = {
    "no_prior_experience": "No prior experience required",
    "prior_experience": "Prior track experience",
    "minimum_track_days": "Minimum track days",
    "solo_signoff": "Solo sign-off",
    "instructor": "Instructor required",
    "organizer_approval": "Organizer approval",
}


def event_fingerprint(event: Event) -> str:
    values = {
        key: getattr(event, key)
        for key in [
            "title",
            "organizer",
            "track_canonical",
            "track_config",
            "start_date",
            "end_date",
            "details_url",
            "registration_url",
        ]
    }
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def group_brief(group: DrivingGroup) -> str:
    facts = []
    if group.point_by != "unknown":
        facts.append(POINT_BY_LABELS[group.point_by])
    if group.passing_zones != "unknown":
        facts.append(ZONE_LABELS[group.passing_zones])
    sentence = "; ".join(facts) + "." if facts else "Passing rules unverified."
    if group.requirements:
        sentence += " Entry: " + "; ".join(r.text.rstrip(".") for r in group.requirements) + "."
    return f"{group.name}: {sentence}"


def rules_brief(report: RulesReport) -> str:
    if report.groups:
        return "\n".join(group_brief(group) for group in report.groups)
    if report.status == "not_found":
        return "Passing rules and entry requirements were not found in the checked sources."
    return "Passing rules and entry requirements still need verification."
