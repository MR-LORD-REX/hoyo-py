# HSR notes and progress

`fetch_notes` returns `Notes`: stamina/training/weekly counters, assignments and
provider timestamps. Durations are Python `timedelta`, not formatted strings;
use `.total_seconds()`. `observed_at` is the provider's timestamp, while the
shared `ResponseMeta.fetched_at` is only the local model-construction time.

`period_score` is the current weekly score for Currency Wars or Divergent
Universe, depending on the activity represented by the provider payload.
`period_max_score` is the maximum score unlocked for that corresponding weekly
activity. They are scores, not Simulated Universe world numbers.

In Enka player statistics, `max_simulated_universe_world` is instead the
highest unlocked Simulated Universe world/challenge. Its provider alias contains
`Score`, but the normalized field is a world value, not a score.

`fetch_achievements` returns medal counts and category totals.
`fetch_exploration` returns world/map treasure counts. This is not a complete
quest or collectible completion model. All three methods require explicit owner
cookies. The public `Overview` type appears inside `Profile`.

::: hoyo.games.hsr.models.notes
    options:
      members: [Notes, Expedition]

::: hoyo.games.hsr.models.progress
    options:
      members:
        - AchievementProgress
        - AchievementCategory
        - ExplorationProgress
        - WorldProgress
        - MapProgress
        - Overview
        - Role
