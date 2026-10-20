from ..models import Event, DrivingGroup
from ..rules import event_fingerprint
from .models import PolicyVersion, PolicyBinding


def inherit_groups(
    event: Event, policy: PolicyVersion, binding: PolicyBinding, overrides: list[DrivingGroup]
) -> list[DrivingGroup]:
    if (
        binding.event_id != event.event_id
        or binding.policy_id != policy.policy_id
        or not binding.event_url
        or not binding.link_quote
        or policy.organizer_id != event.organizer
        or (binding.event_context and binding.event_context != event_fingerprint(event))
        or (
            policy.season is not None
            and not event.start_date.year <= policy.season <= event.end_date.year
        )
        or (policy.region and policy.region != event.region)
        or (policy.venue and policy.venue != event.track_canonical)
    ):
        return overrides
    groups = list(overrides)
    for base in policy.groups:
        mapped = binding.aliases.get(base.name, base.name)
        if mapped not in binding.offered_groups or not binding.group_quotes.get(mapped):
            continue
        if mapped.lower() not in binding.group_quotes[mapped].lower():
            continue
        match = next(
            (g for g in groups if g.name == mapped and g.applies_on == base.applies_on), None
        )
        if match:
            if match.point_by == "unknown":
                match.point_by = base.point_by
            if match.passing_zones == "unknown":
                match.passing_zones = base.passing_zones
            if not match.requirements:
                match.requirements = base.requirements
            if not match.coaching:
                match.coaching = base.coaching
            match.evidence.extend(base.evidence)
        else:
            groups.append(base.model_copy(update={"name": mapped, "availability": ""}, deep=True))
    return groups
