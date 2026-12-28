"""Canonical venues and explicit layout matching; no guessed default layouts."""

import re

from .models import Model, Region


class VenueMatch(Model):
    track_canonical: str
    region: Region
    state: str
    layout_id: str | None = None
    track_config: str | None = None
    reference: str


# Display order for the page and the terminal: north to south along the coast.
REGIONS: dict[str, str] = {
    "northwest": "Northwest",
    "norcal": "NorCal",
    "socal": "SoCal",
    "southwest": "Southwest",
}
STATES = ("CA", "OR", "WA", "NV", "AZ")

CATALOG = {
    "buttonwillow": VenueMatch(
        track_canonical="Buttonwillow Raceway Park",
        region="SoCal",
        state="CA",
        reference="https://buttonwillowraceway.com/track-info/",
    ),
    "willow": VenueMatch(
        track_canonical="Willow Springs International Raceway",
        region="SoCal",
        state="CA",
        reference="https://www.willowspringsraceway.com/",
    ),
    "chuckwalla": VenueMatch(
        track_canonical="Chuckwalla Valley Raceway",
        region="SoCal",
        state="CA",
        reference="https://chuckwallavalleyraceway.com/",
    ),
    "laguna": VenueMatch(
        track_canonical="WeatherTech Raceway Laguna Seca",
        region="NorCal",
        state="CA",
        reference="https://www.countyofmonterey.gov/government/government-links/weathertech-raceway",
    ),
    "sonoma": VenueMatch(
        track_canonical="Sonoma Raceway",
        region="NorCal",
        state="CA",
        reference="https://www.sonomaraceway.com/",
    ),
    "thunderhill": VenueMatch(
        track_canonical="Thunderhill Raceway Park",
        region="NorCal",
        state="CA",
        reference="https://thunderhill.com/",
    ),
    "pacific": VenueMatch(
        track_canonical="Pacific Raceways",
        region="Northwest",
        state="WA",
        reference="https://pacificraceways.com/",
    ),
    "ridge": VenueMatch(
        track_canonical="The Ridge Motorsports Park",
        region="Northwest",
        state="WA",
        reference="https://www.ridgemotorsportspark.com/",
    ),
    "qlispe": VenueMatch(
        track_canonical="Qlispé Raceway Park",
        region="Northwest",
        state="WA",
        reference="https://www.qrpracing.com/",
    ),
    "portland": VenueMatch(
        track_canonical="Portland International Raceway",
        region="Northwest",
        state="OR",
        reference="https://portlandraceway.com/",
    ),
    "oregon": VenueMatch(
        track_canonical="Oregon Raceway Park",
        region="Northwest",
        state="OR",
        reference="https://oregonraceway.com/",
    ),
    "lvms": VenueMatch(
        track_canonical="Las Vegas Motor Speedway",
        region="Southwest",
        state="NV",
        reference="https://www.lvms.com/",
    ),
    "spring-mountain": VenueMatch(
        track_canonical="Spring Mountain Motor Resort",
        region="Southwest",
        state="NV",
        reference="https://www.springmountainmotorsports.com/",
    ),
    "podium": VenueMatch(
        track_canonical="Podium Club at Attesa",
        region="Southwest",
        state="AZ",
        reference="https://www.podiumclub.com/",
    ),
    "inde": VenueMatch(
        track_canonical="Inde Motorsports Ranch",
        region="Southwest",
        state="AZ",
        reference="https://indemotorsports.com/",
    ),
    "firebird": VenueMatch(
        track_canonical="Firebird Motorsports Park",
        region="Southwest",
        state="AZ",
        reference="https://firebirdmotorsportspark.com/",
    ),
    "radford": VenueMatch(
        track_canonical="Radford Racing School",
        region="Southwest",
        state="AZ",
        reference="https://www.radfordracingschool.com/",
    ),
    "arizona-motorsports": VenueMatch(
        track_canonical="Arizona Motorsports Park",
        region="Southwest",
        state="AZ",
        reference="https://arizonamotorsportspark.com/",
    ),
}

# First match wins. Patterns name a venue the way organizers and registration
# platforms write it; a bare town or state name is never enough.
PATTERNS = [
    ("buttonwillow", r"buttonwillow"),
    ("laguna", r"laguna|weathertech"),
    ("thunderhill", r"thunderhill"),
    ("willow", r"willow(?!s\b)"),
    ("chuckwalla", r"chuckwalla"),
    ("sonoma", r"sonoma"),
    ("pacific", r"pacific raceways?"),
    ("ridge", r"ridge motorsports"),
    ("qlispe", r"qlisp[ée]|spokane (?:county )?raceway"),
    ("portland", r"portland int|portland raceway"),
    ("oregon", r"oregon raceway"),
    ("lvms", r"las vegas motor speedway|\blvms\b"),
    ("spring-mountain", r"spring mountain"),
    ("podium", r"podium club|\battesa\b"),
    ("inde", r"\binde motorsports"),
    ("firebird", r"firebird|wild horse pass"),
    ("radford", r"radford racing"),
    ("arizona-motorsports", r"arizona motorsports park"),
]
# A stated layout is recorded; without one the layout stays unknown.
MULTI_LAYOUT = {"buttonwillow", "willow", "thunderhill", "lvms", "firebird"}
DIRECTIONAL = {"willow", "chuckwalla", "oregon", "podium", "inde"}


def match_venue(name: str, config: str | None = None) -> VenueMatch | None:
    text = f"{name} {config or ''}".lower()
    key = next((key for key, pattern in PATTERNS if re.search(pattern, text)), None)
    if key is None:
        return None
    layout, label = (None if key in MULTI_LAYOUT else key), config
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
    elif key == "lvms":
        if re.search(r"\borc\b|outside road course", text):
            layout, label = "lvms-outside", "Outside Road Course"
        elif re.search(r"infield|inside road course", text):
            layout, label = "lvms-infield", "Infield Road Course"
    elif key == "firebird":
        for side in ("east", "west", "main"):
            if re.search(rf"\b{side}\b", text):
                layout, label = f"firebird-{side}", side.title()
                break
    if key in DIRECTIONAL:
        direction = re.search(r"\b(ccw|cw)\b", text)
        if direction:
            label = f"{label or ''} {direction[1].upper()}".strip()
    return CATALOG[key].model_copy(update={"layout_id": layout, "track_config": label})
