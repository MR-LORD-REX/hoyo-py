"""Overseas web-record signing observed on the HoYoLAB record page."""

import hashlib
import secrets
import string
import time

from ...core.locale import Language


def make_ds(*, timestamp: int | None = None, nonce: str | None = None) -> str:
    """Generate overseas DS; optional inputs support deterministic tests."""
    timestamp = int(time.time()) if timestamp is None else timestamp
    nonce = nonce or "".join(secrets.choice(string.ascii_letters) for _ in range(6))
    payload = f"salt=6s25p5ox5y14umn1p61aqyyvbvvl3lrt&t={timestamp}&r={nonce}"
    digest = hashlib.md5(payload.encode(), usedforsecurity=False).hexdigest()
    return f"{timestamp},{nonce},{digest}"


def record_headers(language: Language) -> dict[str, str]:
    """Create fresh headers without cookie/device identifiers."""
    return {
        "DS": make_ds(),
        "Origin": "https://act.hoyolab.com",
        "Referer": "https://act.hoyolab.com/",
        "x-rpc-app_version": "1.5.0",
        "x-rpc-client_type": "5",
        "x-rpc-language": language.hoyolab,
        "User-Agent": "hoyo-async/0.1.0a1 (async Python data SDK)",
    }
