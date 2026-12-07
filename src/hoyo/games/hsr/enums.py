"""HSR enums and the region names used by hsr_cards."""

from enum import StrEnum

from ..._vendor.enka_hsr.enums import Element, Path, RelicType, StatType, TraceType
from ...core.auth import validate_uid
from ...core.errors import UnsupportedRegionError

__all__ = ["Element", "Path", "RelicType", "StatType", "TraceType", "Server", "Schedule", "Mode"]


class Server(StrEnum):
    """Renderer-compatible server values. HK/TW is intentionally unsupported."""

    ASIA = "prod_official_asia"
    USA = "prod_official_usa"
    EUROPE = "prod_official_eur"
    EUROPE_ALIAS = "prod_official_eu"
    CHINA = "prod_official_cn"
    SEA = "prod_official_sea"

    @classmethod
    def for_uid(cls, uid: int | str) -> "Server":
        """Use hsr_cards' prefix mapping; an explicit server handles other cases."""
        value = validate_uid(uid)
        if value.startswith(("1", "8")):
            return cls.ASIA
        if value.startswith("6"):
            return cls.USA
        if value.startswith("7"):
            return cls.EUROPE
        if value.startswith("5"):
            raise UnsupportedRegionError("HK/TW is not supported yet.")
        raise UnsupportedRegionError("Cannot infer region; pass an explicit supported server.")


class Schedule(StrEnum):
    """Upstream current/previous record selector."""

    CURRENT = "1"
    PREVIOUS = "2"


class Mode(StrEnum):
    """Record modes, independent of localized labels."""

    MOC = "moc"
    PURE_FICTION = "pure_fiction"
    SHADOW = "shadow"
    ANOMALY = "anomaly"
    CURRENCY_WARS = "currency_wars"
