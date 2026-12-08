# Authentication

## General credentials

Constructor precedence is a complete explicit cookie pair, then a complete
process-environment pair, then the exact configured `.env` file. Partial pairs
are rejected rather than mixed between sources. File loading does not mutate
`os.environ`. Pass `env_file=None` to disable file loading.

Preferred keys are `HOYO_LTOKEN_V2`, `HOYO_LTUID_V2`, `HSR_GAME_UID`. Legacy
`lttoken`/`ltuid` names remain accepted with a deprecation warning. `.env` alone
still needs a game UID, either from configuration or the constructor.

`HSR_GAME_UID` selects the HSR client's default game account. Cookie keys are
shared across HoYoLAB games; each game client selects its own UID setting, so
future clients can use `GENSHIN_GAME_UID` or `ZZZ_GAME_UID` independently.

```python
from hoyo import Credentials

general = Credentials(
    ltoken_v2="replace-token", ltuid_v2="replace-account-id", game_uid="800000001"
)
```

`Credentials` masks secrets in representations and ordinary JSON dumps.
`as_cookies()` explicitly reveals them for HTTP use. Do not log that result.

## Owner methods

Owner methods require a `private_cookies=` argument on every call. A supplied
`game_uid` in that credential object must match the requested UID. If omitted,
the upstream service determines access. HSR profile, single-character,
all-character and cookie-verification calls also fetch the record card using
the cookie account ID internally, then match game ID, game UID and region.
Callers do not need to provide a separate HoYoLAB account ID. Each game's
client reference lists which methods require owner access.

## General and public methods

General methods use the client's general credentials/default UID. When a method
supports a personalized override, provide `private_cookies` plus `uid`, or
include `game_uid` in those cookies. A UID-only override is rejected.

Public record methods always require `uid`. Their optional
`private_cookies` argument changes authentication, without assuming those
cookies own a public target. There is no fallback when an explicit override
is invalid.

## Game-specific rules

Game UIDs, supported regions, owner methods and record availability belong to
the [game reference](../games/index.md). For the current implementation, see
[HSR methods](../games/hsr/api/hoyolab.md) and [HSR regions](../games/hsr/regions.md).
Enka clients are independent and never resolve HoYoLAB credentials.
