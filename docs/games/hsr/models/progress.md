# HSR notes and progress

`fetch_notes` returns `Notes`: stamina/training/weekly counters, assignments and
provider timestamps. Durations are Python `timedelta`, not formatted strings;
use `.total_seconds()`. `observed_at` is the provider's timestamp.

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
