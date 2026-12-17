# Inventory profile audit protocol — December 16, 2026

Development audit of previously inspected reports, not a new holdout claim. Freeze the original seventeen-event training set before December 12 UTC. Test on all ten separately selected reports from the five-event part-level cohort and five-event alternative cohort, deduplicating IDs and combos. Preserve current catalog and rules; exclude modular/integrated/combined and banned or unavailable parts through the shared rules profile.

Profiles are the owner's inventory; synthetic profiles with the top 4, 8, or 12 supported parts per category by distinct training-event incidence, tied by normalized name and ID; and all supported conventional catalog parts. Synthetic quantities are one. Profiles use no holdout part frequencies. Broad catalog availability is retrospective, not a claim those parts were available at each historical date. These profiles are diagnostics, not representative samples of users.

Run the production ranker unchanged and record failures. Where its 5,000-product limit blocks a profile, enumerate all legal triples of training-reported buildable combos, ordered by the current support/name ordering, selecting maximum reported-combo coverage then event support and the first stable tie. If a fully reported legal lineup exists, excluding unreported combos cannot change the best objective or tie order. Label this an offline exact-objective result, not a successful full-catalog production run. Check equivalence on profiles where production ranking succeeds. A hindsight ceiling uses only buildable holdout combos and is never treated as a prediction.

Report inventory-conditioned coverage, matched recommended combos, combo-event supports, buildable misses with/without training support, part conflicts, and the hindsight ceiling. Inspect per-event results and preserve full private combo-level details under ignored local storage. No scoring changes or new source imports are authorized by this diagnostic.

## Results

All five profiles completed their audit on ten previously inspected events containing forty-seven distinct conventional-role combos. Production ranking succeeded on the owner and all three synthetic profiles. The broad profile returned `search_limit` at 183,612 product candidates; the separate offline exact-objective enumeration completed. It matched production part-ID ordering on all four tractable profiles, and all resulting lineups passed the shared validator.

| Synthetic profile | Buildable test combos / 47 | Exact training evidence among buildable | Matches out of 3 | Combo-event supports | Events hit / 10 |
| --- | --- | --- | --- | --- | --- |
| Top 4 parts per category | 9 | 7 | 2 | 9 | 8 |
| Top 8 | 26 | 15 | 2 | 9 | 8 |
| Top 12 | 31 | 15 | 2 | 9 | 8 |
| Broad catalog, offline exact objective | 46 | 15 | 2 | 9 | 8 |

The larger profiles select the same lineup despite substantially increased buildable coverage. A lower-training-count exact combo is available without part conflicts and appears in five test events, while the selected third combo appears in none. A hindsight substitution using only training-reported combos raises supports from nine to fourteen and event hits from eight to ten. This isolates a support-ranking generalization gap beyond inventory restrictions. It does not validate that substitution prospectively or identify a proven better weighting.

Of broad profile's forty-four buildable misses, thirteen had exact training evidence and thirty-one did not. Many misses conflict with the selected core and cannot coexist in one lineup. Top4 already achieves its hindsight objective, so raw buildable-miss count alone is not a quality target. The broad profile excludes one otherwise conventional-role test combo because two component configurations are unknown. Modular/integrated observations outside conventional-role combos are not included in these counts.

Next priorities are sparse exact-evidence search for wide inventories (with safe fallbacks), broader independent training coverage, and repeated multi-profile chronological evaluation before proposing another weighting change. Synthetic training-top-N inventories are diagnostic rather than representative, and current catalog availability is retrospective. Full private inventory results and per-combo reasons are in `data/local/INVENTORY-PROFILE-AUDIT.md` and `inventory-profile-results.json`; reproduce with `python -m data.local.audit_profiles` under the local database environment. No production code or database was changed by this audit.
