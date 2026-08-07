# Player ID Crosswalk

## The problem

Sleeper and nflverse use different player identifiers. Sleeper calls Ja'Marr
Chase `4034`; nflverse calls him `00-0036900`. Nothing joins until this is
resolved — and player identity is the join key for every downstream model.

## Approach

Three tiers, most reliable first, with the method retained as a column so
consumers can exclude fuzzy matches:

1. **direct** — Sleeper's own payload carries `gsis_id` for many players
2. **crosswalk** — the DynastyProcess `ff_playerids` mapping table
3. **name_match** — normalized name plus position, as a last resort

A `row_number()` dedup guards against tier 3 matching multiple crosswalk rows
for common names. Without it, duplicate keys would silently fan out every
downstream join.

## The type trap

`ff_playerids.sleeper_id` is BIGINT; Sleeper's API returns VARCHAR. Joining
without an explicit cast returns zero rows and raises no error — tier 3 then
silently absorbs everything tier 2 should have caught. The uniqueness test
still passes, which is exactly why the match-method distribution needs to be
inspected rather than assumed.

## Results (2026-08-07)

| Method | Players | Share |
|---|---|---|
| crosswalk | 1,595 | 54.5% |
| direct | 1,322 | 45.2% |
| name_match | 10 | 0.3% |

**Unresolved: 0 across QB, RB, WR, TE, K.**

The small `name_match` share is the evidence the cast is working. A large
fuzzy tier would indicate tier 2 had silently failed.

## Downstream impact

Draft board matches 452 of 459 eligible FantasyPros rankings (98.5%). The
residual is name-format differences on a handful of players.

## Test

`assert_crosswalk_coverage` fails the build if more than 5% of established
skill-position players (2+ years experience) are unresolved. Rookies and
practice-squad churn are excluded — they're legitimately hard to match and
a test that can't fail is worse than no test.