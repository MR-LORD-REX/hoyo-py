"""Predictable .env resolution without global environment mutation."""

from __future__ import annotations

import os
import warnings
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values

from .auth import CookieInput, Credentials, coerce_credentials, validate_uid
from .errors import ConfigurationError, MissingCredentialsError, UIDMismatchError

_ALIASES = {
    "HOYO_LTOKEN_V2": ("ltoken_v2", "lttoken"),
    "HOYO_LTUID_V2": ("ltuid_v2", "ltuid"),
}
_UID_ALIASES = ("default_uid", "game_uid")


def _value(
    source: Mapping[str, str | None], canonical: str, *, aliases: tuple[str, ...] | None = None
) -> str | None:
    if primary := source.get(canonical):
        return primary
    legacy = _ALIASES.get(canonical, ()) if aliases is None else aliases
    present = [(alias, source[alias]) for alias in legacy if source.get(alias)]
    if len({value for _, value in present}) > 1:
        raise ConfigurationError(f"Conflicting deprecated aliases for {canonical}.")
    if present:
        warnings.warn(
            f"Use {canonical} instead of legacy environment keys.", DeprecationWarning, stacklevel=3
        )
        return present[0][1]
    return None


def resolve_defaults(
    cookies: CookieInput | None,
    game_uid: int | str | None,
    env_file: str | Path | None,
    *,
    uid_env_key: str,
) -> tuple[Credentials, str]:
    """Resolve one whole cookie pair and a default UID, with explicit precedence."""
    explicit = coerce_credentials(cookies) if cookies is not None else None
    if explicit is not None and game_uid is not None:
        if explicit.game_uid is not None and explicit.game_uid != validate_uid(game_uid):
            raise UIDMismatchError("Constructor UID and credentials.game_uid disagree.")
    environment: Mapping[str, str | None] = os.environ
    needs_file = explicit is None or (game_uid is None and explicit.game_uid is None)
    file_values: Mapping[str, str | None] = {}
    if needs_file and env_file is not None and Path(env_file).is_file():
        file_values = dotenv_values(env_file)
    credentials = explicit
    if credentials is None:
        for source in (environment, file_values):
            token, account = _value(source, "HOYO_LTOKEN_V2"), _value(source, "HOYO_LTUID_V2")
            if token or account:
                if not token or not account:
                    raise MissingCredentialsError(
                        "Configure both HOYO_LTOKEN_V2 and HOYO_LTUID_V2."
                    )
                credentials = coerce_credentials({"ltoken_v2": token, "ltuid_v2": account})
                break
    if credentials is None:
        raise MissingCredentialsError("Pass cookies or configure HOYO_LTOKEN_V2 and HOYO_LTUID_V2.")
    selected_uid = game_uid if game_uid is not None else credentials.game_uid
    if selected_uid is None:
        selected_uid = _value(environment, uid_env_key, aliases=_UID_ALIASES) or _value(
            file_values, uid_env_key, aliases=_UID_ALIASES
        )
    if selected_uid is None:
        raise ConfigurationError(
            f"Pass game_uid or configure {uid_env_key} for the default account."
        )
    return credentials, validate_uid(selected_uid)
