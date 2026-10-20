from ..config import Settings
from .base import Source
from .clubregistration import ClubRegistration
from .hooked_on_driving import HookedOnDriving
from .motorsportreg import MotorsportReg
from .socal_drivers_club import SoCalDriversClub
from .speed_district import SpeedDistrict
from .speed_ventures import SpeedVentures
from .speedsf import SpeedSF
from .official import OFFICIAL_CONFIGS, OrganizerSource

SOURCE_TYPES = [
    MotorsportReg,
    SpeedVentures,
    ClubRegistration,
    SpeedDistrict,
    SpeedSF,
    HookedOnDriving,
    SoCalDriversClub,
]


def build_sources(settings: Settings) -> list[Source]:
    available = [source() for source in SOURCE_TYPES] + [
        OrganizerSource(config) for config in OFFICIAL_CONFIGS
    ]
    known = {source.source_id for source in available}
    unknown = set(settings.sources) - known
    if unknown:
        raise ValueError(f"Unknown sources: {', '.join(sorted(unknown))}")
    return (
        [source for source in available if source.source_id in settings.sources]
        if settings.sources
        else [
            source
            for source in available
            if source.source_id not in {"motorsportreg", "clubregistration"}
        ]
    )
