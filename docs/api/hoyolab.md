# HoYoLAB HSR methods

`Hoyo.HSR` aliases `HSRClient`. All fetches are async. Owner methods require
explicit private cookies. Calendar projections share one cached upstream
response. Public record methods require a target UID.

Return families:

- `fetch_notes` returns [Notes](../models/progress.md).
- `fetch_showcase` returns [OwnedShowcase](../models/characters.md).
- `fetch_achievements` and `fetch_exploration` return
  [owner progress](../models/progress.md).
- `fetch_calendar`, `fetch_events`, `fetch_banners`, `fetch_endgames` return
  [calendar/schedule wrappers](../models/calendar.md).
- `fetch_moc`, `fetch_pf`, `fetch_shadow` return
  [EndgameRecord](../models/endgame.md).
- `fetch_anomaly` returns `AnomalyRecords`; `fetch_cw` returns `CurrencyWars`.
- `fetch_profile` returns [Profile](../models/profile.md).

Compatibility spellings `fetch_MOC`, `fetch_PF`, `fetch_CW` alias the lowercase
methods. Prefer lowercase in new code. `Schedule.CURRENT` is `"1"` and
`PREVIOUS` is `"2"`; only modes advertising a previous-period selector accept it.

::: hoyo.games.hsr.client.HSRClient
    options:
      members:
        - __init__
        - close
        - fetch_notes
        - fetch_showcase
        - fetch_achievements
        - fetch_exploration
        - fetch_calendar
        - fetch_events
        - fetch_banners
        - fetch_endgames
        - fetch_moc
        - fetch_pf
        - fetch_shadow
        - fetch_anomaly
        - fetch_cw
        - fetch_profile
