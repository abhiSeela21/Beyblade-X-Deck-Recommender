# Fresh event comparison protocol

## Second batch protocol

Before opening the second batch's combo reports, retain the same seventeen-event training cohort, December 12 cutoff, December 15 endpoint, inventory, catalog and scoring settings. Seek three or four additional events with announcement authors absent from the current reviewed mapping and distinct from each other. Select using dates and explicit stage-format evidence. Retain all selections regardless of outcome, noting unavailable or ineligible reports. Report this batch separately and cumulatively with the first three fresh events. Previously inspected reports never enter training. All metrics and random-baseline settings remain as below.

Selection closed at two events before outcome capture because other reviewed candidates lacked sufficient format evidence, used Counter Battle, had already captured outcomes, or lacked a located exact announcement. Neophoenix's Dragoons Domain and Spin for Initiative add two distinct announcement accounts outside the existing reviewed mapping. Spin's verification additionally relies on its linked Maryland guide, which explicitly defines a three-Bey 3on3 deck, sequential use and cycling, and best-of-three four-point sets. The guide is saved privately as `data/local/batch2-spin-guide.txt`.

### Second batch results

| New event / UTC date | Current matches out of 3 | Part-level matches out of 3 |
| --- | --- | --- |
| Neophoenix’s Dragoons Domain / December 12 | 2 | 1 |
| Spin for Initiative #3 / December 13 | 1 | 1 |

The second batch contains thirteen distinct conventional combos, five buildable from the owner's inventory. Across this batch the current ranker matches two distinct recommended combos with three combo-event supports; part-level evidence matches one with two supports. Both hit both events.

Across all five fresh events, part-level evidence has zero wins, four ties, and one loss on matched-combo count. The current ranker matches two distinct recommended combos with five combo-event supports, compared with one and four for part-level evidence. Both hit four events. Summing per-event matched counts yields five versus four; these are recurring combo-event pairs, not five and four distinct combos. The cumulative reports contain twenty-nine distinct conventional combos, seven buildable from the inventory. This small selected sample favors retaining the current ranker; it does not establish a general performance difference or battle win rates.

The new reports added 23 observations with no new catalog parts. One new event record was created; the other previously existed as a pending record without ranking evidence. Both are newly verified and excluded from training. Replay created zero parts, events, or observations. Local coverage is now 25 available verified events and 239 observations, with three pending records excluded. The two announcement accounts are distinct from each other and all previously reviewed accounts. Existing evaluation and optimizer tests passed 32 cases.

Detailed private outputs are `data/local/batch2-holdout-results.json` and `cumulative-holdout-results.json`; source review is in `batch2-research.md`. Reproduce with `python -m data.local.run_fresh_holdout batch2` or `cumulative` under the local database environment. Training is explicitly restricted to original pre-cutoff IDs for both runs. Settings were retained without outcome-driven tuning.

Recorded December 15, 2026 before opening additional combo reports.

Compare the existing current ranker and the existing part-level evidence scorer without changing scoring settings. Use the owner's current inventory and catalog. Train only on the seventeen previously imported eligible events dated before December 12 UTC. Exclude the three previously inspected December 12–13 holdout events entirely. Test only newly selected, source-verified events dated December 12–15 UTC, selected using dates and organizer stage descriptions before retrieving combos. Seek three or four events, retaining all selected events with available eligible reports regardless of outcome.

Primary metrics are matched recommended combos out of three and distinct combo-event support. Also report events with a hit, per-event results, buildable holdout combo coverage, and the existing baselines with 500 random trials and seed 0. All test reports are excluded from training. No scoring tuning follows this run.

This is a fresh-report retrospective check using current inventory and catalog. Selection is limited by available reports and explicit stage verification. Metrics concern reporting recurrence rather than battle results. The original holdouts have already been inspected repeatedly.

## Results

All three selected reports were available. Import added three events and 27 observations, bringing the eligible cohort to 23 events and 216 observations. Replay added zero parts, events, or observations. No catalog parts were created. The training set remained the original seventeen events.

| New event / UTC date | Current matches out of 3 | Part-level matches out of 3 |
| --- | --- | --- |
| Battle of the Sage’s #13 / December 12 | 1 | 1 |
| Droolers Unlimited #1 / December 12 | 0 | 0 |
| One Up TCG #3 / December 14 | 1 | 1 |

Across the combined reports, each method matched one distinct recommended combo, with two combo-event supports and hits in two of three events. These are the same combo recurring across two events, not two distinct matched combos. The reports contained eighteen distinct conventional combos, of which three were buildable from the owner's inventory. Stable ordering and the positional part-popularity baseline matched zero. Random lineups averaged 0.032 matched combos over 500 trials; 3.2% matched or exceeded the current ranker. This is a descriptive baseline comparison, not a significance test.

The methods differ in training support: the current lineup contains three previously reported combos with fifteen combo-event supports; the part-level lineup contains two with twelve supports. Their fresh-report metrics nevertheless tie. This batch provides no additional evidence for replacing the production ranker with part-level scoring. Three selected reports and limited inventory coverage leave substantial uncertainty. Continue collecting untouched reports before tuning or promotion.

Source selections and exclusions are documented in [SOURCES.md](SOURCES.md#fresh-report-holdout--december-15-2026). Private artifacts are `data/local/fresh-holdout-results.json`, `fresh-import-summary.json`, `frozen-training-events.json`, and `fresh-event-research.md`. The local runners are `data/local/import_fresh_events.py` and `run_fresh_holdout.py`. Evaluation asserted exactly seventeen training events, no overlap with the original test reports, and no selected report in the original cohort. Existing evaluation and optimizer tests passed 32 cases.
