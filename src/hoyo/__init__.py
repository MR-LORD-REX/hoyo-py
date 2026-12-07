"""Async typed HoYoLAB/Enka data SDK, initially for Honkai: Star Rail."""

import logging

from .client import Hoyo
from .core.auth import Credentials
from .core.locale import Language
from .core.models import AssetPolicy, IconSources
from .games.hsr.assets import AssetStore
from .games.hsr.client import HSRClient
from .games.hsr.enka_client import EnkaHSRClient
from .games.hsr.enums import Element, Mode, Path, RelicType, Schedule, Server, StatType, TraceType

__version__ = "0.1.0a1"
__all__ = [
    "Hoyo",
    "Credentials",
    "Language",
    "AssetPolicy",
    "IconSources",
    "AssetStore",
    "HSRClient",
    "EnkaHSRClient",
    "Element",
    "Mode",
    "Path",
    "RelicType",
    "Schedule",
    "Server",
    "StatType",
    "TraceType",
]

logging.getLogger(__name__).addHandler(logging.NullHandler())
