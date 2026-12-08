# HSR info, profiles and verification

## Public HoYoLAB info

`HSRClient.fetch_info(uid)` returns `Info`: game UID/region, `player: PlayerInfo`,
public overview, nullable `profile_icon` and `background_image`, and five
concise endgame sections.

The `role/basicInfo` endpoint supplies `player.nickname`, `player.level`,
`player.region` and the avatar URL. The index supplies counts and the phone
background, plus an avatar fallback when the basic response has no avatar.
`player.profile_icon` and `player.background_image` match the corresponding
top-level fields. Empty personal URLs become `None`; the region display label
is unavailable in this public response.

Public access uses the configured general account cookies; it does not require
the target player's private cookies or a HoYoLAB account ID. The upstream
endpoint still requires login, and unauthenticated requests are rejected.

Endgame sections retain explicit availability:

- `available`: typed data was returned.
- `not_played`: the response explicitly indicates no play/record.
- `unavailable`: the endpoint denies access or the record is inaccessible.
- `failed`: another typed API failure occurred for this section.

Unavailable data is never replaced with a zero-star clear. Core identity/overview,
authentication and verification-challenge failures raise. `strict=True` raises
for any mode failure. `schedule` selects current/previous periods only for the
modes that support them. Use direct record methods for full floors and lineups.

Fetch public player identity and record summaries together:

```python
from hoyo import HSRClient


async def public_player(hoyolab: HSRClient, uid: str) -> None:
    info = await hoyolab.fetch_info(uid)
    print(info.player.nickname, info.player.level, info.overview.achievements)
```

## Owner profiles

`HSRClient.fetch_profile(uid, private_cookies=owner)` returns `Profile`: all
`Info` fields plus `player: PlayerInfo` and `characters: list[CharacterSummary]`.
The roster includes all owned characters returned by the authenticated index,
including characters outside the public display. Profile parsing does not
require relics, traces or final character stats.

The SDK obtains the HoYoLAB account ID from the explicit cookies internally.
It selects the record-card entry matching HSR game ID `6`, the requested game
UID and the region. Nickname, level and the region label come from that entry;
personal icons come from the index. The game's card banner is not used as the
player's phone background. Empty or missing personal URLs become `None`.

Light-cone paths require the shared asset metadata, loaded lazily for profiles
with equipped cones. `AssetPolicy.STRICT` raises for missing required mappings;
`BEST_EFFORT` keeps known fields, makes unavailable metadata fields nullable and
records issues. The cone's path is independent of the character's path.

## Enka profiles

`EnkaHSRClient.fetch_profile(uid)` returns `EnkaProfile` with the same `player`,
UID, TTL, region, scope and metadata as `fetch_characters`. Its `characters`
contain compact entries instead of calculated builds. Enka's roster contains
public featured characters rather than the entire owned roster.

Both providers use `CharacterSummary` fields `id`, `icon`, `rarity`, `path`,
`element`, `level`, `name` and `light_cone`. A cone summary has `name`, `rarity`,
`path`, `icon` and `level`. `light_cone` is `None` when unequipped. Field names
match the detailed models; IDs identify exact character forms.

```python
from hoyo import Hoyo


async def select_character(uid: str) -> None:
    async with Hoyo.EnkaHSR() as client:
        profile = await client.fetch_profile(uid)
        for entry in profile.characters:
            print(entry.id, entry.name)
        if profile.characters:
            result = await client.fetch_character(uid, profile.characters[0].id)
            print(result.character.stats)
```

## Verification

`EnkaHSRClient.verify_uid(uid)` returns `VerificationResult[Player]`.
`HSRClient.verify_cookies(uid, private_cookies=owner)` returns
`VerificationResult[PlayerInfo]`. The latter checks both the record-card role
and the authenticated index. A public record card alone cannot validate a cookie.
Neither verification method parses detailed character builds or endgame records.

- Success: `success=True`, `player` is populated.
- Invalid/missing UID, rejected cookies or mismatched ownership: `success=False`,
  `player=None`, and `issue` explains the failure.
- Network failures, rate limits, maintenance, verification challenges and
  unexpected response schemas raise the corresponding typed error. They are
  not reported as invalid credentials or an invalid UID.

Verification uses the normal response cache and its TTL. Use a
[fresh-response cache configuration](../../../reference/caching.md) when a
new upstream check is needed.

::: hoyo.games.hsr.models.profile
    options:
      members: [Info, Profile, EnkaProfile, Section, EndgameSummary]
