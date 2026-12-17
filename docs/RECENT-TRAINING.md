# Recent training expansion protocol — December 16, 2026

Before new outcome capture, restrict additions to November 12–December 11 UTC, no more than thirty days before the December 12 cutoff. Existing seventeen training events already lie inside this window. This is an operational freshness boundary for this experiment, not an empirically established optimal meta horizon. No prior-year reports are added.

Select four to six additional verified events using stage evidence, dates, and organizer diversity before reading combos. Prefer accounts absent from the existing mapping; retain all selected eligible results regardless of outcome. Event-specific optional rules remain documented but may differ. Record unavailable reports separately.

Preserve the original ten-event holdout, original part catalog and all five inventory profiles, including exact synthetic part IDs chosen from the original training set. Save the baseline, add eligible training events and rerun unchanged current scoring. Do not recompute synthetic part choices from expanded evidence. Compare buildability, matched combos, combo-event supports, per-event hits and miss reasons. Label broad-catalog offline exact-objective results separately from the production candidate-limit failure.

These holdouts have already been inspected repeatedly. This comparison is development evidence, not fresh validation; any gain needs confirmation on another untouched cohort. Production scoring and global historical evidence policy are not changed by this local cohort experiment.

## Imported evidence

Six events were selected and verified before combo capture. All additions occurred December 5–6, 2026 UTC, six to seven days before the holdout cutoff. No prior-year events were used. They have six distinct listed organizer usernames; numeric account IDs remain unverified, so no new numeric organizer mapping was inferred.

| Event | Listed organizer | Verified stages |
| --- | --- | --- |
| Buzz Bowl 21 | Temak | 3on3 five-point Swiss / four-point best-of-three single elimination |
| Impulse Awaken Saga | Latte | First-stage 3on3 five-point Swiss only; Counter finals excluded |
| Out-the-Top Week 0 | RAW | 3on3 four-point Swiss / four-point double elimination |
| Dark Phoenix Cup | Dan | 3on3 four-point Swiss / four-point best-of-three single elimination |
| Off-Grounds Showdown 1 | UVA_Beyblade | 3on3 five-point Swiss / four-point best-of-three single elimination |
| A Christmas Miracle: Looty's Lair | Chris0621 | 3on3 five-point Swiss / seven-point single elimination |

Browser Event Info and stage controls were read before combo reports; no Results panel was inspected for selection. Captured API identities matched the reviewed titles and canonical URLs. Import added six event records and 63 observations, with zero new catalog parts. Impulse has eleven first-stage observations and seven finals-only observations; those seven do not contribute 3on3 evidence. Replay created zero records. All six additions supplied eligible evidence, increasing the training cohort from seventeen to twenty-three events. The local database now contains thirty-six events with verified eligible evidence and 350 stored observations, including the seven excluded Counter-finals-only observations in this batch.

## Fixed-profile comparison

| Profile | Matched combos before → after, out of 3 | Combo-event supports before → after | Events hit before → after, out of 10 | Buildable combos with training evidence before → after |
| --- | --- | --- | --- | --- |
| Owner inventory | 2 → 2 | 7 → 7 | 6 → 6 | 7 → 8 |
| Frozen top4 per category | 2 → 2 | 9 → 9 | 8 → 8 | 7 → 7 |
| Frozen top8 | 2 → 2 | 9 → 9 | 8 → 8 | 15 → 17 |
| Frozen top12 | 2 → 2 | 9 → 9 | 8 → 8 | 15 → 17 |
| Broad catalog, offline exact objective | 2 → 2 | 9 → 9 | 8 → 8 | 15 → 18 |

Buildability remains 10, 9, 26, 31 and 46 of the forty-seven distinct conventional test combos respectively. Every profile selects the same three-combo set as before; support ordering changes in some larger profiles. Expanded evidence strengthens the existing choices without adding holdout coverage. The larger-profile Aero Pegasus 1-50 Rush selection rises from five to seven training supports while still absent from these test reports. The original generalization concern remains unresolved.

The broad production call still hits the 5,000-candidate limit at 183,612 candidates. Its row is the separate offline exact-objective calculation; that calculation exactly matches production part-ID ordering on every tractable profile. No production search/scoring changes were made. Hindsight results are diagnostic only and are unchanged by this expansion.

The thirty-day window is a chosen freshness bound for this experiment; no claim is made that it fully tracks meta shifts. These additions provide more recent independent source coverage, but the inspected ten-event comparison gives no evidence of a recommendation gain. Subsequent scoring or window choices need an untouched test cohort and repeated chronological evaluation.

Private reproducibility artifacts: `data/local/frozen-inventory-profiles.json`, `inventory-profile-results.json` (preserved baseline), `inventory-profile-expanded-results.json`, `recent-training-import-summary.json`, and `recent-training-research.md`. Run `python -m data.local.audit_profiles --expanded` under the local database environment. The script restricts additions by IDs and dates, asserts the original seventeen training events remain present, and verifies the ten held-out event IDs are disjoint. Existing ranking/evaluation checks passed 35 tests; stage, WBO and import checks passed 43 tests using isolated local schemas.
