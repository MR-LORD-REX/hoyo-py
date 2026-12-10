# HSR character builds

Import shared build types from `hoyo.games.hsr.models.character`. The models and
Enka calculations were copied from enka-py 2.8.0 and adapted locally under GPL;
they do not import the installed upstream package at runtime.

`OwnedCharacters.characters` contains all detailed characters returned for the
authenticated owner. `EnkaCharacters.characters` contains public featured builds.
Both responses include player information. `OwnedCharacter` and `EnkaCharacter`
replace the list with one `character` field. Request an exact `id` from a
[compact profile](profile.md); an absent ID raises `CharacterNotFoundError`.
Only the selected build is parsed, so an unrelated character's missing metadata
does not prevent fetching a known selected character.

`light_cone` may be `None` in both detailed and compact models when unequipped.
`provider`, `issues`, and `missing_fields` explain differences. Unknown upstream
additions remain available in `model_extra`. Models support `model_dump_json()`
and `model_validate_json()` round trips; computed values are recalculated.

## Precision and equipment

`character.stats` maps `StatType` to `Stat`; percentage values are ratios (for
example, `0.1` represents 10%).
Native `raw_value`, `base_value` and `added_value` preserve displayed precision.
Enka calculations use the pinned metadata/calculation subset. A native build
does not pretend rounded display values have Enka calculation precision.
`formatted_value` returns unchanged native display text when present.
Calculated percentages truncate once to one decimal place; SPD rounds to two
decimal places with trailing zeroes, matching Enka's website. Numeric values
retain their original precision independently of display formatting.
Relic/trace contribution properties use upstream base-stat enum keys (for
example `CRIT_RATE_BASE`), while final character stats use `CRIT_RATE`.

Native character and light-cone ascension is inferred from the level caps
20, 30, 40, 50, 60 and 70. Levels 1 to 20 imply phase 0, levels 21 to 30 imply
phase 1, and so on through levels 71 to 80 at phase 6. Both models set
`ascension_inferred=True`; Enka's reported promotion values keep it `False`.
`max_level` follows the inferred phase.

At exactly a breakpoint, the player may already have ascended without leveling
again. Detailed HoYoLAB methods compare the native base HP, ATK and DEF against
the character and equipped cone promotion tables. Each candidate combines
character and cone base values before truncating to HoYoLAB's integer display
precision. With both levels at breakpoints, all four phase combinations are
checked; an unequipped cone contributes zero.

Only one matching combination confirms the phases and their `max_level` values.
For example, Misha at level 70 with native bases 1183 HP, 558 ATK and 369 DEF and
no cone resolves to phase 6 (`max_level=80`). Missing base values, unsupported
display precision, no match or multiple matches retain the minimum phases and
`ascension` or `light_cone.ascension` in `missing_fields`. All candidate metadata
must be available before a phase can be confirmed. Derived phases retain
`ascension_inferred=True`, and native character totals stay unchanged.

Detailed HoYoLAB methods lazily load the shared metadata for equipped cones
and characters at promotion breakpoints, including unequipped characters.
`light_cone.stats` contains `BASE_HP`, `BASE_ATK` and `BASE_DEF` calculated from
the `promotions.equipment` row for the cone ID and ascension phase:

```text
HP  = BaseHP      + HPAdd      * (level - 1)
ATK = BaseAttack  + AttackAdd  * (level - 1)
DEF = BaseDefence + DefenceAdd * (level - 1)
```

These retain fractional precision and native localized base-stat labels.
`raw_value` stays `None` because the values are calculated rather than displayed
by the native endpoint. `stats_available=True` means all three were calculated.
Superimposition and conditional passive effects are excluded from this base
stat block. The character's native final stats already include equipment and
are preserved without adding the cone values again.

At an ambiguous cone promotion boundary, `light_cone.stats=[]` and
`stats_available=False` remain explicit until the phase can be resolved.
Missing or invalid promotion metadata raises `MissingAssetError` in strict
mode; `BEST_EFFORT` returns the native build with empty cone stats, issues and
`light_cone.stats` in `missing_fields`. Unresolved character phases retain their
own `ascension` marker and any asset issue. Known cone phases can still supply
their stats when character promotion metadata is unavailable. Unequipped cones
remain `None`; an unequipped character outside a breakpoint needs no metadata.

Native light-cone paths use the same metadata store. An unavailable mapping
retains `Path.NONE` and a `missing_fields` marker. Native relic `set_id` and
`set_name` currently remain unpopulated even when their metadata is available.
Relic `reported_roll_counts` preserves native counts, without inventing exact
sub-affix IDs or step sizes.

HoYoLAB's final property list can omit damage bonuses for other elements.
The returned stat list follows HoYoLAB, including those omissions. Native
display values also cannot recover the exact fractional totals calculated
from Enka inputs.

Relic slots 1 to 6 are head, hands, body, feet, planar sphere and link rope.
Prefer `RelicType.PLANAR_SPHERE` and `LINK_ROPE`; historical upstream aliases
`ROPE`/`ORBIT` retain their numeric values for compatibility.

Native traces preserve activation/stages and eidolon boosts. Memosprite details,
special/series skills and enhancement IDs remain typed/preserved separately;
they are not silently folded into conventional trace/stat calculations.
Use `trace.skill_stages` for native localized names and descriptions; flat
trace labels and `max_level` currently remain unpopulated. Extra native
eidolons are preserved in `extra_eidolons` and are not also mapped into
`affinitive_eidolons`. Native `is_assist=False` is a model default rather than
an observed support-character flag. The `missing_fields` list tracks selected
enrichment gaps and is not an exhaustive list of these provider differences.
See [image variants](../assets.md) before selecting artwork.

## Enka levels and calculated components

Enka `enhancedId` is normalized into `enhancement_id` and the `enhanced` flag.
Base character/rank identities remain unchanged; enhanced point matching uses
an enhanced-scoped compatibility mapping only after exact matching fails.

Enka traces expose `trained_level`, `eidolon_bonus` and effective `level`.
All unlocked applicable rank additions accumulate, and enrichment can run again
without adding them twice. `max_level` remains the metadata's trained cap rather
than an asserted effective cap. Native trace levels already include rank boosts
and are not passed through this Enka bonus calculation.

For Elation skills, E3 and E5 can independently add one level each. The library
sums these additions; the website captured in December 2026 overwrites the
duplicate key and shows only one. This is an intentional metadata-based policy
difference; a synthetic E5 level test is not an observed live E5 game capture.

Enka final HP/ATK/DEF/SPD now retain precise `base_value` and `added_value` from
the calculation layers. Each displayed component is formatted independently;
rounded base plus rounded added can therefore be one below the displayed total.
Percentage baseline splits remain unset rather than borrowing native semantics.

An Enka relic with missing numeric properties can be reconstructed from complete
main/sub-affix IDs, roll counts, tier steps and pinned coefficients. The result
sets `stats_derived=True`; existing nonempty properties remain untouched.
Incomplete or invalid inputs fail in strict mode. Best-effort responses report
the missing relic-stat path and leave final character stats unavailable, rather
than returning totals calculated without the unresolved relic.

::: hoyo.games.hsr.models.characters
    options:
      members: [OwnedCharacters, OwnedCharacter, EnkaCharacters, EnkaCharacter]

::: hoyo.games.hsr.models.character.CharacterSummary

::: hoyo.games.hsr.models.character.LightConeSummary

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
