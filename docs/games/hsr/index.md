# Honkai: Star Rail

HSR provides two independent asynchronous clients:

- [HoYoLAB](api/hoyolab.md): `Hoyo.HSR` fetches authenticated game records,
  calendar schedules, and owner data with explicitly supplied private cookies.
- [Enka](api/enka.md): `Hoyo.EnkaHSR` fetches public featured builds without
  HoYoLAB credentials.

Both providers use the same [character-build types](models/characters.md).
Native HoYoLAB character totals and labels come from HoYoLAB. Detailed
light-cone HP/ATK/DEF, path enrichment and boundary ascension matching use
the shared game metadata;
`BEST_EFFORT` preserves native builds when that metadata is unavailable.

## Setup

Read the shared [authentication guide](../../guides/authentication.md), then
check [HSR region rules](regions.md) and [assets/image variants](assets.md).
HSR supports all thirteen languages listed in the
[language guide](../../guides/localization.md).
For an operational coverage summary, see the [HSR support matrix](support.md).

## Public methods and return models

- Owner methods return [notes/progress](models/progress.md) and
  [detailed character builds](models/characters.md).
- Calendar methods return separate [events, banners and endgame schedules](models/calendar.md).
- Public clear methods return [MoC, PF, Shadow, Anomaly and Currency Wars records](models/endgame.md).
- `fetch_info` returns [public player identity, counts and endgame section states](models/profile.md).
- Profiles provide [compact character selection and player identity](models/profile.md),
  followed by a single detailed character or all detailed characters.
- Verification methods check an Enka UID or explicit HoYoLAB owner cookies.
- [Game enums](api/enums.md) describe regions, periods, modes and character properties.

Endgame schedules mean available/upcoming challenge windows, excluding events.
Clear records describe the selected period rather than a claimed lifetime best.
HK/TW is currently unsupported; the provider uses international HoYoLAB routing.
