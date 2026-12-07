# Character builds

Import shared build types from `hoyo.games.hsr.models.character`. The models and
Enka calculations were copied from enka-py 2.8.0 and adapted locally under GPL;
they do not import the installed upstream package at runtime.

`OwnedShowcase.characters` contains all detailed characters returned for the
authenticated owner. `EnkaShowcase.characters` contains public featured builds.
`provider`, `issues`, and `missing_fields` explain differences. Unknown upstream
additions remain available in `model_extra`. Models support `model_dump_json()`
and `model_validate_json()` round trips; computed values are recalculated.

## Precision and equipment

`character.stats` maps `StatType` to `Stat`; percentage values are ratios.
Native `raw_value`, `base_value` and `added_value` preserve displayed precision.
Enka calculations use the pinned metadata/calculation subset. A native build
does not pretend rounded display values have Enka calculation precision.
Relic/trace contribution properties use upstream base-stat enum keys (for
example `CRIT_RATE_BASE`), while final character stats use `CRIT_RATE`.

Native responses do not report character/light-cone ascension or the cone's
isolated stat block: these use `None`/`stats_available=False`, and `max_level`
is `None` when ascension is unknown. Relic `reported_roll_counts` preserves
native counts, without inventing exact sub-affix IDs or step sizes.

Relic slots 1?6 are head, hands, body, feet, planar sphere and link rope.
Prefer `RelicType.PLANAR_SPHERE` and `LINK_ROPE`; historical upstream aliases
`ROPE`/`ORBIT` retain their numeric values for compatibility.

Native traces preserve activation/stages and eidolon boosts. Memosprite details,
special/series skills and enhancement IDs remain typed/preserved separately;
they are not silently folded into conventional trace/stat calculations.
See [image variants](../guides/assets.md) before selecting artwork.

::: hoyo.games.hsr.models.showcase
    options:
      members: [OwnedShowcase, EnkaShowcase]

::: hoyo.games.hsr.models.character.Character

::: hoyo.games.hsr.models.character.LightCone

::: hoyo.games.hsr.models.character.Relic

::: hoyo.games.hsr.models.character.RelicSubAffix

::: hoyo.games.hsr.models.character.Stat

::: hoyo.games.hsr.models.character.Trace

::: hoyo.games.hsr.models.character.Eidolon

::: hoyo.games.hsr.models.character.Player

::: hoyo.games.hsr.models.character.PlayerStats

::: hoyo.games.hsr.models.character.ServantDetail

::: hoyo.games.hsr.models.character.NativeSkill

::: hoyo.games.hsr.models.character.NativeProperty

::: hoyo.games.hsr.models.character.CharacterIcon

::: hoyo.games.hsr.models.character.LightConeIcon
