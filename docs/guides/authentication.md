# Authentication and regions

## General credentials

Constructor precedence is a complete explicit cookie pair, then a complete
process-environment pair, then the exact configured `.env` file. Partial pairs
are rejected rather than mixed between sources. File loading does not mutate
`os.environ`. Pass `env_file=None` to disable file loading.

Preferred keys are `HOYO_LTOKEN_V2`, `HOYO_LTUID_V2`, `HOYO_GAME_UID`. Legacy
`lttoken`/`ltuid` names remain accepted with a deprecation warning. `.env` alone
still needs a game UID, either from configuration or the constructor.

```python
from hoyo import Credentials, Hoyo

general = Credentials(
    ltoken_v2="replace-token", ltuid_v2="replace-account-id", game_uid="800000001"
)
client = Hoyo.HSR(general, env_file=None)
```

`Credentials` masks secrets in representations and ordinary JSON dumps.
`as_cookies()` explicitly reveals them for HTTP use. Do not log that result.

## Owner methods

`fetch_notes`, `fetch_showcase`, `fetch_achievements`, and `fetch_exploration`
require a `private_cookies=` argument on every call. A supplied `game_uid` in
that credential object must match the requested UID. If omitted, the upstream
service determines whether the pair owns the target. The library cannot infer
game ownership from `ltuid_v2`.

## Calendar overrides and public records

`fetch_calendar`, `fetch_events`, `fetch_banners`, and `fetch_endgames` use
general credentials/default UID. To personalize them for another account,
provide `private_cookies` plus `uid`, or include `game_uid` in those cookies.
A UID-only override is rejected.

Public endgame/profile methods always require `uid`. Their optional
`private_cookies` argument changes authentication, without assuming those
cookies own a public target. There is no fallback when an explicit override
is invalid.

## Regions

The accepted renderer-compatible names are `prod_official_asia`,
`prod_official_usa`, `prod_official_eur`, `prod_official_eu`,
`prod_official_cn`, and `prod_official_sea`. `Server` exposes each value.
Inference follows `hsr_cards`: prefixes `1`/`8` map to Asia, `6` to USA, `7`
to Europe. Prefix `5` raises `UnsupportedRegionError` (HK/TW unsupported).
Other UID formats need an explicit supported server.

These names preserve the renderer contract; they do not route to a separate
mainland service or imply every regional alias was live-tested. The current
provider base is the international HoYoLAB service. An explicit region can be
supplied per call; another target never accidentally inherits the general
account's inferred region.
