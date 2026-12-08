"""HSR routes, purposes and access rules; account routes live with the provider."""

from ...providers.hoyolab.endpoints import RECORD_BASE_URL, HoYoLABEndpoint

GAME_ID = 6
BASE_URL = RECORD_BASE_URL + "hkrpg/api/"
ENKA_UID_URL = "https://enka.network/api/hsr/uid/{uid}"

INDEX = HoYoLABEndpoint("index", "Overview, personal icons and compact roster", "public", BASE_URL)
BASIC_INFO = HoYoLABEndpoint(
    "role/basicInfo", "Public player nickname, level, region and avatar", "public", BASE_URL
)
NOTES = HoYoLABEndpoint("note", "Real-time owner stamina and assignments", "owner", BASE_URL)
CHARACTERS = HoYoLABEndpoint(
    "avatar/info", "All detailed owner character builds", "owner", BASE_URL, ttl=60
)
ACHIEVEMENTS = HoYoLABEndpoint(
    "achievement_info", "Owner achievement categories", "owner", BASE_URL
)
EXPLORATION = HoYoLABEndpoint("chest_info", "Owner treasure progress", "owner", BASE_URL)
CALENDAR = HoYoLABEndpoint(
    "get_act_calender", "Events, warps and endgame schedules", "general", BASE_URL, ttl=60
)
MEMORY_OF_CHAOS = HoYoLABEndpoint("challenge", "Memory of Chaos records", "public", BASE_URL)
PURE_FICTION = HoYoLABEndpoint("challenge_story", "Pure Fiction records", "public", BASE_URL)
APOCALYPTIC_SHADOW = HoYoLABEndpoint(
    "challenge_boss", "Apocalyptic Shadow records", "public", BASE_URL
)
ANOMALY = HoYoLABEndpoint("challenge_peak", "Anomaly Arbitration records", "public", BASE_URL)
CURRENCY_WAR = HoYoLABEndpoint("grid_fight", "Currency Wars records", "public", BASE_URL)
PERIODIC_ACT = HoYoLABEndpoint(
    "periodic_act",
    "Observed periodic activity data; no public SDK method",
    "public",
    BASE_URL,
    implemented=False,
)

ENDPOINTS = (
    INDEX,
    BASIC_INFO,
    NOTES,
    CHARACTERS,
    ACHIEVEMENTS,
    EXPLORATION,
    CALENDAR,
    MEMORY_OF_CHAOS,
    PURE_FICTION,
    APOCALYPTIC_SHADOW,
    ANOMALY,
    CURRENCY_WAR,
    PERIODIC_ACT,
)
