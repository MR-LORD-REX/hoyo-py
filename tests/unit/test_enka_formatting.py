"""Formatting regressions checked against Enka's public browser wrappers."""

import pytest

from hoyo import StatType
from hoyo.games.hsr.models.character import Stat


@pytest.mark.parametrize(
    "value,expected",
    [
        (142.2, "142.20"),
        (110.8, "110.80"),
        (204.932, "204.93"),
        (110.805, "110.81"),
        (142.1999, "142.20"),
        (110.125, "110.13"),
        (1.005, "1.00"),
        (98.0, "98.00"),
    ],
)
def test_speed_matches_javascript_to_fixed(value, expected):
    assert Stat(type=StatType.SPD, value=value).formatted_value == expected
    assert Stat(type=StatType.SPEED_DELTA, value=value).formatted_value == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        (0.417, "41.7%"),
        (0.103, "10.3%"),
        (0.181, "18.1%"),
        (0.145, "14.5%"),
        (0.13499999999999998, "13.4%"),
        (0.135, "13.5%"),
        (0.5511999999999999, "55.1%"),
        (0.180999, "18.0%"),
    ],
)
def test_percentage_matches_single_browser_truncation(value, expected):
    assert Stat(type=StatType.CRIT_RATE, value=value).formatted_value == expected


@pytest.mark.parametrize(
    "kind,value,display",
    [
        (StatType.SPD, 204.0, "204"),
        (StatType.EFFECT_HIT_RATE, 0.417, "41.7%"),
        (StatType.BREAK_EFFECT, 0.103, "10,3%"),
        (StatType.CRIT_DMG_BASE, 0.181, "18.1%"),
        (StatType.DEF_BOOST, 0.145, "14.5%"),
    ],
)
def test_native_display_is_not_reformatted(kind, value, display):
    stat = Stat(type=kind, value=value, raw_value=display)
    expected = "204.00" if kind == StatType.SPD else display
    assert stat.raw_value == display
    assert stat.formatted_value == expected
    restored = type(stat).model_validate_json(stat.model_dump_json())
    assert restored.raw_value == display and restored.formatted_value == expected
