# HSR calendar and schedules

One calendar endpoint returns separate banner, event and challenge arrays.
`fetch_endgames` reads only challenge entries. It does not include events and
does not fetch anyone's clear records. Available/upcoming mean entries exposed
by HoYoLAB for the selected account/region; an unannounced season cannot be
inferred from an empty list.

`Calendar` is the full response. `Events.events`, `Banners.characters`/
`light_cones` and `EndgameSchedules.schedules` are convenient projections.
`EndgameSchedules.available` and `.upcoming` evaluate windows against the
provider's `server_time`. Unix times are aware UTC `datetime` values.

::: hoyo.games.hsr.models.calendar
    options:
      members:
        - Calendar
        - Events
        - Banners
        - EndgameSchedules
        - EndgameSchedule
        - Event
        - Banner
        - FeaturedItem
        - Item
        - TimeWindow
