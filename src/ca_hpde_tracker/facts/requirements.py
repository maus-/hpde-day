import re
from decimal import Decimal
from typing import Literal

from .models import Contract

WORDS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
    )
)
WORDS.update(
    dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
)


class NumericThreshold(Contract):
    value: Decimal
    unit: str = "track_days"
    comparator: Literal["gte", "gt", "eq", "lte", "lt"] = "gte"


class RequirementValue(Contract):
    kind: str
    text: str
    modality: Literal["requirement", "recommendation", "permission"] = "requirement"
    condition: str = ""
    threshold: NumericThreshold | None = None


def number(text):
    if text.isdigit():
        return int(text)
    parts = text.replace("-", " ").split()
    if not parts or any(p not in WORDS for p in parts):
        return None
    return sum(WORDS[p] for p in parts)


def parse_track_day_threshold(text: str) -> NumericThreshold | None:
    lower = text.lower()
    if re.search(r"recommend|suggest|optional|typically", lower):
        return None
    pattern = r"(at least|more than|minimum(?: of)?|greater than|less than|at most|exactly|must have)\s+(\d+|[a-z]+(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)\s+(?:days?(?: of)? (?:high.speed )?track|track days?)"
    match = re.search(pattern, lower)
    if not match:
        return None
    value = number(match[2])
    if value is None:
        return None
    compare = {
        "more than": "gt",
        "greater than": "gt",
        "less than": "lt",
        "at most": "lte",
        "exactly": "eq",
    }.get(match[1], "gte")
    return NumericThreshold.model_validate(dict(value=Decimal(value), comparator=compare))


def normalize_requirement(kind: str, text: str) -> RequirementValue:
    condition = re.search(r"\b(to drive solo|if .+|when .+)", text, re.I)
    return RequirementValue(
        kind=kind,
        text=text,
        condition=condition[0] if condition else "",
        modality="recommendation"
        if re.search(r"recommend|suggest|optional", text, re.I)
        else "permission"
        if kind == "no_prior_experience"
        else "requirement",
        threshold=parse_track_day_threshold(text),
    )
