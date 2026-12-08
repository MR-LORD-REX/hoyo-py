# HSR endgame records

MoC, PF and Shadow return `EndgameRecord` for `Schedule.CURRENT` or `PREVIOUS`.
`best_floor`/`stars` describe that period, not a lifetime maximum. `need_all`
requests returned stage details. `StageAvatar` is a reference, not a full build.

Anomaly returns `AnomalyRecords` with returned periods, `best`, optional role and
`has_more`. This initial client requests the endpoint's current selector; it
does not claim exhaustive history. Currency Wars returns `CurrencyWars` with
brief information, archive summaries and an archive/lineup when supplied.

Fields without an upstream timezone remain `GameTime` components, not
timezone-aware instants; the SDK does not infer a local timezone or convert
them to UTC. Additional mode-specific upstream keys survive in `model_extra`,
while the stable core uses typed teams, avatars, archive roles and equipment.
Unrecognized new keys need not block existing consumers, but are not promised
fully modeled.

Treat `model_extra` as diagnostic/provider data rather than a compatibility
guarantee. Endgame availability, missing records and incomplete sections must
remain distinct from a valid record with zero stars or an empty lineup.

::: hoyo.games.hsr.models.endgame
    options:
      members:
        - EndgameRecord
        - RecordPeriod
        - Floor
        - Team
        - StageAvatar
        - GameTime
        - AnomalyRecords
        - AnomalySummary
        - AnomalyPeriodRecord
        - PeakPeriod
        - PeakBattle
        - CurrencyWars
        - CurrencyWarsBrief
        - Division
        - ArchiveBrief
        - CurrencyWarsArchive
        - Lineup
        - CurrencyWarsRole
        - CurrencyWarsEquipment
