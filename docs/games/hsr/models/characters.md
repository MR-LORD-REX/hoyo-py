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
Both providers use the same `Character`, `Relic`, `Stat`, `Trace`, `Eidolon`
and `EquippedRelicSet` types. Provider-specific fields remain available, and
unsupported information stays `None` rather than acquiring a guessed value.

## Precision and equipment

`character.stats` maps `StatType` to `Stat`; percentage values are ratios (for
example, `0.1` represents 10%).
Native `raw_value`, `base_value` and `added_value` preserve displayed precision.
Enka calculations use the pinned metadata/calculation subset. A native build
does not pretend rounded display values have Enka calculation precision.
`formatted_value` preserves native display text, except that SPD and SPD
contributions use the shared two-decimal display: native `204` becomes `204.00`
and `9.5` becomes `9.50`. `raw_value` and the numeric value remain unchanged;
padding does not recover missing fractional precision. Integer HP/ATK/DEF and
native one-decimal percentages keep their existing display rules.
Calculated percentages truncate once to one decimal place; SPD rounds to two
decimal places with trailing zeroes, matching Enka's website. Numeric values
retain their original precision independently of display formatting.

Native relic substats use the same canonical types as Enka: CRIT Rate, CRIT DMG,
Effect Hit Rate, Effect RES and Break Effect map to `CRIT_RATE`, `CRIT_DMG`,
`EFFECT_HIT_RATE`, `EFFECT_RES` and `BREAK_EFFECT`. Main properties retain their
upstream contribution types, such as `CRIT_RATE_BASE`. Flat HP/ATK/DEF
contributions stay distinct from percentage boosts. Native `property_id`
preserves the original numeric identifier.

Character, light-cone and stat `name` fields prefer validated labels from the
selected Enka language map. Missing or unresolved labels fall back to the native
response. When metadata overrides a native label, `native_name` retains that
original label; otherwise it is `None`. Relic item names and native eidolon
descriptions remain provider supplied.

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

Detailed HoYoLAB methods lazily load the shared metadata for equipped relics,
equipped cones and characters at promotion breakpoints. A relic-equipped build
can require metadata even when its cone is unequipped. A completely unequipped
character outside a breakpoint needs no metadata load.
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
localized `set_name` resolve through the item's metadata, without changing its
numeric properties. Missing set information stays `None` and is reported under
the configured asset policy. Native relic sub-affix IDs, steps and hidden
fractional values are not reconstructed.

HoYoLAB's final property list can omit damage bonuses for other elements.
The returned stat list follows HoYoLAB, including those omissions. Native
display values also cannot recover the exact fractional totals calculated
from Enka inputs.

Relic slots 1 to 6 are head, hands, body, feet, planar sphere and link rope.
Prefer `RelicType.PLANAR_SPHERE` and `LINK_ROPE`; historical upstream aliases
`ROPE`/`ORBIT` retain their numeric values for compatibility.

Native traces, additional eidolons and image purposes are described below.
The `missing_fields` list tracks selected enrichment gaps and is not an
exhaustive availability map. See [image variants](../assets.md#character-image-purposes)
before selecting artwork.

## Equipped sets and roll preferences

Both providers expose `character.equipped_relic_sets` for cavern sets and
`character.equipped_planar_sets` for planar sets. Each `EquippedRelicSet` contains
`set_id`, localized `name` and `relic_count`. Cavern counts are active
piece thresholds: two or three equipped pieces produce `2`, four or more produce
`4`. Two different two-piece cavern sets remain two entries.

Planar entries require a sphere and rope from the same set, always with
`relic_count=2`; single pieces and mismatched planar sets are omitted. The
adapters distinguish categories by relic slot `type`: slots 1–4 are cavern
pieces, slot 5 is `PLANAR_SPHERE`, and slot 6 is `LINK_ROPE`. Metadata flags do
not override the equipped slots. Planar entries appear only in the planar list.
The original equipped items remain in `character.relics` if an application
needs their actual counts.

Metadata lookup uses item ID, set ID and localization hash. Required missing
metadata fails in strict mode; best effort keeps known IDs/thresholds and leaves
unavailable names `None`, with issues and missing-field paths. Set summaries omit
artwork because the supplied set-icon paths are unavailable upstream. Relic item
artwork remains on the original equipped items.

Relic substats expose `stat.roll_count`: HoYoLAB supplies `times`, and Enka
supplies `cnt` joined to the stat through affix property metadata. These counts
include the initial contribution. The runtime `stat.upgrade_count` subtracts
that initial contribution, so four reported rolls mean three upgrades. It is
`None` when the count is unknown and is not a serialized field. Legacy
`relic.reported_roll_counts` and raw Enka `sub_affix_list` remain available.
Missing legacy Enka affix metadata leaves roll counts `None` without rejecting
an otherwise usable build; no numeric value or tier step is inferred.

HoYoLAB `character.preferred_stats` contains the canonical `recommended` and
`custom` lists, `is_custom_valid`, the `selected` list, its `source`, per-type
`counts` and `total`. A valid empty custom list remains empty and totals zero;
it does not fall back to recommendations. Counts include initial rolls. An
absent selected type counts as zero, while a missing count for an observed
selected substat makes that type and the total `None`. Enka does not report the
owner's native preference configuration, so its `preferred_stats` is `None`.

## Native traces and additional metadata

HoYoLAB trace `level` is already effective, including any applied rank boost.
The parser preserves it and never adds an Enka rank bonus again. In the captured
Pela E6 example, Basic ATK remains level 3, Skill level 6, Ultimate and Talent
level 12, and Technique level 1. The trained cap of 10 does not clamp the
effective Ultimate or Talent level of 12. When the
provider explicitly reports an unboosted trace, `trained_level` equals `level`
and `eidolon_bonus` is zero; boosted or unknown cases leave those values `None`.
Optional tree metadata provides `max_level` as a trained cap.

Native stage text is flattened into `trace.name`/`description` only when matching
effective-level stages agree. Distinct attack or skill variants remain in
`skill_stages`. The parser also preserves activation, `pre_point`, `remake`,
`raw_point_type` and `special_point_type`. A stable semantic skill-role API is
deferred: numeric category4 currently covers both Elation and memosprite nodes.
Use the preserved stage and category metadata without assuming that every
category4 node is a memosprite skill.

Additional native eidolons now populate the same `affinitive_eidolons` list used
by Enka, including their reported names, descriptions and icon sources. Standard
rank remains separate. Acheron's additional entry and standard E1 can share
numeric ID130801 while representing different icons/effects. Legacy native
`extra_eidolons` remains available; it has not been removed.

`is_assist=None` means the provider did not report a support-character flag.
An empty native servant placeholder becomes `servant_detail=None`; meaningful
servant details, special/series skills and enhancement IDs remain preserved.
`figure_path` retains the native card artwork URL when supplied. Existing
provider-specific fields and aliases are retained; field removal is deferred.

## Runtime display helpers

`character.display_stats` returns available final stats in a stable order,
including any remaining provider keys. It does not pad the mapping with absent
elemental damage bonuses or remove returned zero values.
`character.own_dmg_bonus_stat` returns the available bonus for the character's
element, or `None` when absent. The existing `highest_dmg_bonus_stat` remains
available with its original maximum/tie behavior.

These two display helpers and `stat.upgrade_count` are runtime properties rather
than duplicate serialized fields. The full `character.stats` mapping remains
available in JSON.

```python
for stat in character.display_stats:
    print(stat.name, stat.formatted_value)
for relic_set in character.equipped_relic_sets:
    print(relic_set.name, relic_set.relic_count)
for planar_set in character.equipped_planar_sets:
    print(planar_set.name, planar_set.relic_count)
```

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

::: hoyo.games.hsr.models.character.EquippedRelicSet

::: hoyo.games.hsr.models.character.PreferredStats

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
