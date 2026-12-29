from ..config import Settings
from ..venues import STATES
from .base import Source
from .clubregistration import ClubRegistration
from .hooked_on_driving import HookedOnDriving
from .motorsportreg import MotorsportReg
from .nasa import Nasa
from .socal_drivers_club import SoCalDriversClub
from .speed_district import SpeedDistrict
from .speed_ventures import SpeedVentures
from .speedsf import SpeedSF
from .track_night import TrackNight
from .official import OFFICIAL_CONFIGS, organizer_source

SOURCE_TYPES: list[type[Source]] = [
    MotorsportReg,
    SpeedVentures,
    ClubRegistration,
    SpeedDistrict,
    SpeedSF,
    HookedOnDriving,
    SoCalDriversClub,
    Nasa,
    TrackNight,
]
# Connectors replaced by another one; their last listing is dropped on the next run.
RETIRED_SOURCES = ("nasa_socal",)
# California is collected organizer by organizer. The states added later have no
# curated organizer list, so the whole MotorsportReg listing is read for them.
OPEN_LISTING_STATES = tuple(state for state in STATES if state != "CA")


def first_party_clubs() -> str:
    """MotorsportReg club names of organizers that have their own connector here."""
    patterns = [
        r"^speed ventures",
        r"^speed\s*sf",
        r"^speed district",
        r"^socal drivers",
        r"^hooked on driving - california",
        r"^nasa\b",
        TrackNight.msr_clubs,
    ]
    patterns += [config.msr_clubs for config in OFFICIAL_CONFIGS if config.msr_clubs]
    return "|".join(f"(?:{pattern})" for pattern in patterns)


def build_sources(settings: Settings) -> list[Source]:
    available = [source() for source in SOURCE_TYPES] + [
        organizer_source(config) for config in OFFICIAL_CONFIGS
    ]
    known = {source.source_id for source in available}
    unknown = set(settings.sources) - known
    if unknown:
        raise ValueError(f"Unknown sources: {', '.join(sorted(unknown))}")
    if settings.sources:
        return [source for source in available if source.source_id in settings.sources]
    return [
        MotorsportReg(OPEN_LISTING_STATES, first_party_clubs())
        if isinstance(source, MotorsportReg)
        else source
        for source in available
        if source.source_id != "clubregistration"
    ]
