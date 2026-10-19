"""Canonical venues and explicit layout matching; no guessed default layouts."""

import re

from .models import Model, Region


class VenueMatch(Model):
    track_canonical: str
    region: Region
    layout_id: str | None = None
    track_config: str | None = None
    miles: int
    hours: str
    safety_rating: str = "Unknown"
    safety_notes: str = "No independently verified beginner run-off assessment; ask the organizer."
    reference: str


CATALOG = {
    "buttonwillow": VenueMatch(
        track_canonical="Buttonwillow Raceway Park",
        region="SoCal",
        miles=205,
        hours="3.5–5",
        reference="https://buttonwillowraceway.com/track-info/",
    ),
    "willow": VenueMatch(
        track_canonical="Willow Springs International Raceway",
        region="SoCal",
        miles=150,
        hours="2.5–4",
        reference="https://www.willowspringsraceway.com/",
    ),
    "chuckwalla": VenueMatch(
        track_canonical="Chuckwalla Valley Raceway",
        region="SoCal",
        miles=185,
        hours="3–4",
        reference="https://chuckwallavalleyraceway.com/",
    ),
    "laguna": VenueMatch(
        track_canonical="WeatherTech Raceway Laguna Seca",
        region="NorCal",
        miles=385,
        hours="6–8",
        reference="https://www.countyofmonterey.gov/government/government-links/weathertech-raceway",
    ),
    "sonoma": VenueMatch(
        track_canonical="Sonoma Raceway",
        region="NorCal",
        miles=485,
        hours="8–10",
        reference="https://www.sonomaraceway.com/",
    ),
    "thunderhill": VenueMatch(
        track_canonical="Thunderhill Raceway Park",
        region="NorCal",
        miles=565,
        hours="9–11",
        reference="https://thunderhill.com/",
    ),
}


def match_venue(name: str, config: str | None = None) -> VenueMatch | None:
    text = f"{name} {config or ''}".lower()
    key = next((key for key in CATALOG if key in text), None)
    if "weathertech" in text or "laguna seca" in text:
        key = "laguna"
    if key is None:
        return None
    layout, label = None, config
    if key == "buttonwillow":
        if "circuit" in text:
            layout, label = "buttonwillow-circuit", "The Circuit"
        elif re.search(r"classic|\b(?:13|25)\s*(?:c?cw)?\b", text):
            layout = "buttonwillow-classic"
            match = re.search(r"\b(\d{1,2})\s*(ccw|cw)\b", text)
            label = f"{match[1]}{match[2].upper()}" if match else "Classic"
    elif key == "willow":
        if "streets" in text:
            layout, label = "willow-streets", "Streets of Willow"
        elif "big willow" in text:
            layout, label = "willow-big", "Big Willow"
    elif key == "thunderhill":
        if re.search(r"5\s*[- ]?\s*mile", text):
            layout, label = "thunderhill-five", "5-Mile"
        elif re.search(r"west|2\s*[- ]?\s*mile", text):
            layout, label = "thunderhill-west", "2-Mile West"
        elif re.search(r"east|3\s*[- ]?\s*mile", text):
            layout, label = "thunderhill-east", "3-Mile East"
    else:
        layout = key
    if key in {"willow", "chuckwalla"}:
        direction = re.search(r"\b(ccw|cw)\b", text)
        if direction:
            label = f"{label or ''} {direction[1].upper()}".strip()
    return CATALOG[key].model_copy(update={"layout_id": layout, "track_config": label})
