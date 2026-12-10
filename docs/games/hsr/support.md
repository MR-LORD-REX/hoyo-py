# HSR support matrix

This page is the operational summary of the currently implemented HSR surface.
Detailed method signatures and model fields remain in the linked API and model
pages.

## Providers

Provider routes, signing inputs, response fields and rate limits are controlled
upstream and may change. The SDK does not provide an availability SLA.

### HoYoLAB

`Hoyo.HSR` uses the international HoYoLAB game-record service. It supports:

- authenticated owner notes, achievements, exploration and detailed rosters;
- authenticated owner profiles and cookie verification;
- general-account calendar, event, banner and endgame schedule reads;
- public-target info and endgame record reads, subject to provider access rules;
- thirteen localized response languages.

HoYoLAB methods use explicit cookie pairs for owner access. Public-target
methods still use the configured general account where the upstream endpoint
requires login; they do not receive the target player's private cookies unless
the caller explicitly supplies an override.

### Enka

`Hoyo.EnkaHSR` uses Enka's public HSR showcase endpoint. It supports:

- public featured-character profiles;
- one or all detailed featured builds;
- public UID verification;
- revision-pinned HSR metadata updates used for enrichment and calculations.

Enka showcases are not complete owned rosters. They contain characters the
player has chosen to feature publicly.

## Method coverage

**HoYoLAB owner notes and progress**
- Methods: `fetch_notes`, `fetch_achievements`, `fetch_exploration`.
- Access: explicit owner cookie pair on each call.
- Coverage: private stamina, weekly counters, achievement totals and treasure counts.

**HoYoLAB owner profiles and builds**
- Methods: `fetch_profile`, `fetch_character`, `fetch_characters`, `verify_cookies`.
- Access: explicit owner cookie pair on each call.
- Coverage: owned roster and detailed builds; verification does not parse builds.

**HoYoLAB calendar**
- Methods: `fetch_calendar`, `fetch_events`, `fetch_banners`, `fetch_endgames`.
- Access: configured general account.
- Coverage: calendar response and projections for the selected account/region.

**HoYoLAB public target info**
- Method: `fetch_info`.
- Access: general account credentials plus target UID.
- Coverage: public identity, overview and explicit endgame section availability.

**HoYoLAB public target records**
- Methods: `fetch_moc`, `fetch_pf`, `fetch_shadow`, `fetch_anomaly`, `fetch_cw`.
- Access: general account credentials plus target UID.
- Coverage: supported endgame record families, subject to provider access.

**Enka public showcase**
- Methods: `fetch_profile`, `fetch_character`, `fetch_characters`, `verify_uid`.
- Access: no HoYoLAB cookies.
- Coverage: featured characters only, not the full owned roster.

**Enka metadata snapshot**
- Method: `update_assets`.
- Access: no HoYoLAB cookies; network access to declared asset sources.
- Coverage: revision-pinned metadata used for parsing and enrichment.

**HoYoLAB periodic activity**
- Method: no public SDK method.
- Access: not applicable.
- Coverage: route is observed but remains unimplemented.

The method reference pages describe arguments, return models and errors for
[HoYoLAB](api/hoyolab.md) and [Enka](api/enka.md).

## Regions and freshness

The provider uses international HoYoLAB routing. HK/TW is unsupported. UID
inference covers the documented Asia, USA and Europe prefixes; other cases need
an explicit supported `Server` value. See [HSR regions](regions.md).

Endpoint reuse windows vary by method. The default transport endpoint TTL is
30 seconds; calendar, detailed-roster and Enka showcase calls may use longer or
provider-reported TTLs. A cache hit is not proof of a newly observed upstream
response; use native `observed_at` or `server_time` fields where available. See
[response metadata](../../reference/models.md) and [caching](../../reference/caching.md).

## Data boundaries

- A missing or inaccessible endgame record is not a zero-star result.
- `BEST_EFFORT` character parsing can return explicit enrichment gaps; it does
  not invent missing stats, names or metadata.
- Detailed owner and Enka builds share character/relic/trace types, active
  equipped-set thresholds and reported roll fields. Native effective trace
  levels and numeric observations remain provider supplied; SPD padding is
  display-only. See [character builds](models/characters.md).
- Unreported support flags and unavailable field values remain `None`.
  Semantic skill-role classification is deferred, and existing provider fields
  are retained alongside normalized projections.
- HSR durations are represented as `timedelta`, and provider timestamps should
  be interpreted using the model-specific timestamp documentation.
- `Notes.period_score` is the weekly Currency Wars or Divergent Universe score;
  `period_max_score` is the maximum score unlocked for that weekly activity.
- Enka `PlayerStats.max_simulated_universe_world` is the highest unlocked
  Simulated Universe world. The provider wire alias contains `Score`, but the
  normalized value is a world/challenge level, not a score.

## Not implemented

The library currently does not provide other HoYoVerse game clients, HoYoLAB
login or cookie renewal, verification bypass, image downloading, card rendering,
write operations, or a complete quest/collectible catalog.
