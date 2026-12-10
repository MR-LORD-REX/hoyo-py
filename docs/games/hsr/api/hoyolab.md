# HoYoLAB HSR methods

`Hoyo.HSR` aliases `HSRClient`. All fetches are async. Owner methods require
explicit private cookies. Calendar projections share one cached upstream
response. Public record methods require a target UID.

Return families:

- `fetch_notes` returns [Notes](../models/progress.md).
- `fetch_characters` returns all detailed [OwnedCharacters](../models/characters.md).
- `fetch_character` returns one detailed [OwnedCharacter](../models/characters.md).
- `fetch_profile` returns [Profile](../models/profile.md), including all owned
  compact characters. These three methods require explicit owner cookies and
  match the record-card role by HSR game ID, game UID and region.
- `verify_cookies` returns a [verification result](../models/profile.md#verification)
  with player identity and personal icons.
- `fetch_achievements` and `fetch_exploration` return
  [owner progress](../models/progress.md).
- `fetch_calendar`, `fetch_events`, `fetch_banners`, `fetch_endgames` return
  [calendar/schedule wrappers](../models/calendar.md).
- `fetch_moc`, `fetch_pf`, `fetch_shadow` return
  [EndgameRecord](../models/endgame.md).
- `fetch_anomaly` returns `AnomalyRecords`; `fetch_cw` returns `CurrencyWars`.
- `fetch_info` returns public [Info](../models/profile.md): player nickname,
  level, personal icons, overview and endgame summaries. General account
  cookies can query another player's publicly accessible record.

Descriptive names `fetch_memory_of_chaos`, `fetch_pure_fiction` and
`fetch_currency_war` share the contracts of `fetch_moc`, `fetch_pf` and `fetch_cw`.
`Schedule.CURRENT` is `"1"` and
`PREVIOUS` is `"2"`; only modes advertising a previous-period selector accept it.

Detailed owner builds use the shared character models, including localized
canonical labels, equipped set thresholds, native effective trace levels,
additional eidolons and reported roll preferences. Metadata loads for equipped
relics/cones or promotion boundaries. Native numerical observations remain
unchanged. See [character builds](../models/characters.md) for availability and
display rules and [image purposes](../assets.md#character-image-purposes) for
provider artwork aliases.

::: hoyo.games.hsr.client.HSRClient
    options:
      members:
        - __init__
        - close
        - load_assets
        - fetch_notes
        - fetch_characters
        - fetch_character
        - verify_cookies
        - fetch_achievements
        - fetch_exploration
        - fetch_calendar
        - fetch_events
        - fetch_banners
        - fetch_endgames
        - fetch_moc
        - fetch_memory_of_chaos
        - fetch_pf
        - fetch_pure_fiction
        - fetch_shadow
        - fetch_anomaly
        - fetch_cw
        - fetch_currency_war
        - fetch_info
        - fetch_profile
