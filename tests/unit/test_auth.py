import hashlib
import json

import pytest

from hoyo import Credentials, Hoyo, Server
from hoyo.core.auth import coerce_credentials, validate_uid
from hoyo.core.config import resolve_defaults
from hoyo.errors import (
    ConfigurationError,
    MissingCredentialsError,
    UIDMismatchError,
    UnsupportedRegionError,
)
from hoyo.providers.hoyolab.signing import make_ds


@pytest.mark.parametrize(
    "uid,server",
    [
        ("800000001", Server.ASIA),
        ("1800000001", Server.ASIA),
        ("600000001", Server.USA),
        ("700000001", Server.EUROPE),
    ],
)
def test_renderer_region_mapping(uid, server):
    assert Server.for_uid(uid) == server


@pytest.mark.parametrize("uid", ["", "abc", "1", True, "80000000\n1", "?????????"])
def test_invalid_uid(uid):
    with pytest.raises(ConfigurationError):
        validate_uid(uid)


def test_hk_tw_explicitly_unsupported():
    with pytest.raises(UnsupportedRegionError, match="HK/TW"):
        Server.for_uid("500000001")


def test_secrets_masked_and_identity_partitioned(cookies):
    assert "fixture-general-token" not in repr(cookies)
    assert "fixture-general-token" not in cookies.model_dump_json()
    assert "fixture-account" not in cookies.model_dump_json()
    other = Credentials(ltoken_v2="different-token", ltuid_v2="fixture-account")
    assert cookies.identity != other.identity
    assert "fixture-general-token" not in cookies.identity


def test_ds_recipe_deterministic():
    expected = hashlib.md5(b"salt=6s25p5ox5y14umn1p61aqyyvbvvl3lrt&t=123&r=ABCdef").hexdigest()
    assert make_ds(timestamp=123, nonce="ABCdef") == f"123,ABCdef,{expected}"


@pytest.mark.parametrize(
    "value", [None, {}, {"ltoken_v2": "token"}, {"ltoken_v2": "bad;value", "ltuid_v2": "id"}]
)
def test_private_credentials_never_fallback(value):
    with pytest.raises(MissingCredentialsError):
        coerce_credentials(value)


def test_complete_explicit_config_does_not_read_env_file(cookies, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("Unexpected env-file read")

    monkeypatch.setattr("hoyo.core.config.dotenv_values", fail)
    resolved, uid = resolve_defaults(
        cookies, None, tmp_path / "missing.env", uid_env_key="HSR_GAME_UID"
    )
    assert resolved is cookies and uid == "800000001"


def test_env_pair_is_not_mixed_with_file(tmp_path, monkeypatch):
    monkeypatch.setenv("HOYO_LTOKEN_V2", "environment-token")
    for key in ("HOYO_LTUID_V2", "ltuid_v2", "ltuid"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env"
    path.write_text("HOYO_LTUID_V2=file-account\nHSR_GAME_UID=800000001\n")
    with pytest.raises(MissingCredentialsError):
        resolve_defaults(None, None, path, uid_env_key="HSR_GAME_UID")


def test_constructor_uid_mismatch(cookies):
    with pytest.raises(UIDMismatchError):
        Hoyo.HSR(cookies, game_uid="800000002")


def test_env_values_not_mutated(tmp_path, monkeypatch):
    for key in (
        "HOYO_LTOKEN_V2",
        "HOYO_LTUID_V2",
        "HSR_GAME_UID",
        "ltoken_v2",
        "ltuid_v2",
        "lttoken",
        "ltuid",
        "default_uid",
        "game_uid",
    ):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env"
    path.write_text("HOYO_LTOKEN_V2=file-token\nHOYO_LTUID_V2=file-id\nHSR_GAME_UID=800000001\n")
    before = json.dumps(dict(__import__("os").environ), sort_keys=True)
    credentials, uid = resolve_defaults(None, None, path, uid_env_key="HSR_GAME_UID")
    assert uid == "800000001" and credentials.as_cookies()["ltoken_v2"] == "file-token"
    assert json.dumps(dict(__import__("os").environ), sort_keys=True) == before


@pytest.mark.parametrize("uid_env_key", ["HSR_GAME_UID", "GENSHIN_GAME_UID", "ZZZ_GAME_UID"])
def test_uid_environment_setting_is_selected_by_game(monkeypatch, uid_env_key):
    settings = {
        "HSR_GAME_UID": "800000001",
        "GENSHIN_GAME_UID": "800000002",
        "ZZZ_GAME_UID": "800000003",
    }
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    cookies = Credentials(ltoken_v2="fixture-token", ltuid_v2="fixture-account")
    _, uid = resolve_defaults(cookies, None, None, uid_env_key=uid_env_key)
    assert uid == settings[uid_env_key]


def test_hsr_uid_environment_setting_overrides_file(tmp_path, monkeypatch):
    monkeypatch.setenv("HSR_GAME_UID", "800000002")
    path = tmp_path / ".env"
    path.write_text("HSR_GAME_UID=800000001\n")
    cookies = Credentials(ltoken_v2="fixture-token", ltuid_v2="fixture-account")
    client = Hoyo.HSR(cookies, env_file=path)
    assert client.game_uid == "800000002"


@pytest.mark.parametrize("other_key", ["HOYO_GAME_UID", "GENSHIN_GAME_UID", "ZZZ_GAME_UID"])
def test_hsr_does_not_resolve_another_uid_setting(monkeypatch, other_key):
    for key in ("HSR_GAME_UID", "default_uid", "game_uid"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(other_key, "800000001")
    cookies = Credentials(ltoken_v2="fixture-token", ltuid_v2="fixture-account")
    with pytest.raises(ConfigurationError, match="HSR_GAME_UID"):
        Hoyo.HSR(cookies, env_file=None)
