# Diverse alternatives protocol — December 16, 2026

## Additional batch protocol

Before opening additional outcomes, retain the unchanged varied-alternative method, seventeen-event training set, current inventory/catalog, December 12 cutoff and December 16 endpoint. Seek two to four further source-verified events from distinct organizer accounts, preferring accounts outside the reviewed mapping. All previously captured or evaluated combo reports are excluded. Review event identities, dates and stage evidence before capture. Retain all selected results regardless of outcome. Report additional-batch and cumulative results separately, including unavailable reports and inventory coverage. No scoring parameters are tuned after viewing either batch.

Additional verification attempt: the refreshed official list is saved privately as `data/local/diversity2-list.json`. No further event has yet qualified for outcome capture. Exact PSA search found no announcement; Sundown search returned prior series entries. Search subsequently returned HTTP 429, and direct canonical-page access returned HTTP 403 or inaccessible-page errors. No new combo outcomes were opened or imported during this attempt. These access failures are verification blockers, not negative ranking results. Existing evaluation/selection regressions passed 35 tests. The three-event results below remain the latest completed fresh comparison.

### Browser recovery and second-batch results

The subsequent user-requested browser pass resolved the access blocker. PSA Weekly 12/15 (135036) and Sundown Showdown #7 (135089), both December 15 UTC, displayed explicit first/final 3on3 stage controls corroborated by Event Info. PSA lists ikale; Sundown lists MF-BOOM and credits Kaboom!!! and Bleck3v3. These are different organizers; Sundown's series/account is represented in training, so this batch is not an unseen-organizer test. PSA's numeric account ID remains unverified and unmapped.

PSA's initial event page defaults to Results and automatically displayed podium combos during the browser read. Both candidates were already identified before this display, no outcome-based candidate filtering was used, and method settings remained fixed. Nevertheless this browser batch should be described as retrospective with incidental outcome exposure, rather than strictly blinded. Sundown was read on Event Info. Detailed review is in ignored `data/local/diversity2-browser-review.md`.

| New report | Current portfolio matched combos | Varied portfolio matched combos |
| --- | --- | --- |
| PSA Weekly 12/15 | 1 | 1 |
| Sundown Showdown #7 | 0 | 0 |

Both portfolios returned three lineups with the same first choice. Current offers five distinct combos, varied seven. Both matched one combo-event pair in this batch. Eleven distinct conventional combos were reported, three buildable from the inventory. The cumulative five-event comparison contains twenty-seven distinct conventional combos, six buildable. Both portfolios match the same one distinct combo across two events, giving two combo-event supports. Thus all five per-event comparisons tie; no extra held-out coverage has been observed from the varied choices.

Imports added two events and eighteen observations with no new catalog parts; replay created zero records. Eligible coverage is now thirty events and 287 observations. Existing evaluation and selection tests passed 35 cases. Production ranking remains unchanged. Private results are `data/local/diversity2-holdout-results.json` and `diversity-all-holdout-results.json`; reproduce using `python -m data.local.run_fresh_holdout diversity2` or `diversity-all` under the local database environment.

Fixed before inspecting new combo outcomes. Preserve the baseline first lineup. Greedily choose each subsequent lineup by the existing reported-combo coverage then exact distinct-event support, subject to at most one shared exact combo with each earlier lineup and at least the first lineup's reported-combo count. Apply the same inventory and rules. Return up to three lineups; return fewer if infeasible. No unreported-combo promotion, support floors, recency weighting, or part-popularity objective is introduced. This is a greedy portfolio selector, not a globally optimized set of lineups.

Compare against the existing top three, retaining the original seventeen-event training cohort before December 12 UTC and current private inventory/catalog. Exclude all previously inspected holdouts. Select new test events dated December 12–16 using primary format verification before retrieving outcomes. Retain selected reports regardless of result, recording unavailable reports. Seek two to four events.

Primary metric is unique matched offered combos across the portfolio. Secondary metrics are distinct combo-event supports and events with a hit across the union. Report number of lineups, unique combos offered, per-lineup metrics, and training support so extra choice and reduced evidence strength are visible. The first-lineup metrics must be identical. Returning more matching options does not show that users will choose the right option or improve tournament outcomes. These results concern one inventory and a selected cohort.

Use the opt-in CLI flag `--compare-alternatives`. The standard application recommendation path retains its existing behavior pending evaluation. Previously inspected five-event results may be used only as development diagnostics.

## Fresh-report results

Three newly verified reports were available. All three announcement accounts differ from each other and every previously reviewed account. Training remained the original seventeen events. The test reports contain twenty distinct conventional combos; four are buildable from the inventory.

| Test event | Current portfolio matched combos | Diverse portfolio matched combos |
| --- | --- | --- |
| Iowa December Duelfest, December 12 UTC | 1 | 1 |
| Friday Night #107L, December 12 UTC | 0 | 0 |
| RMBA X-Treme #22, December 13 UTC | 0 | 0 |

Both methods returned three lineups. Current offered five distinct combos and diverse offered seven, all with exact training support. Every returned lineup retained three previously reported combos. Current per-lineup training supports were 15, 13, 13; diverse supports were 15, 12, 11. Across the new reports, each portfolio matched one unique combo, one combo-event pair and one event. Each individual lineup also matched one unique combo across the batch. The first lineup was identical by construction.

The method adds variety at lower support for later alternatives, but the additional choices did not improve fresh reporting coverage in this batch. This does not support a production-default change. Three selected events and one inventory leave uncertainty; additional choices are not independently validated improvements or evidence that users will select stronger decks.

Imports added three events and thirty observations, with zero new catalog parts. Replay created zero records. Eligible coverage is now twenty-eight events and 269 observations. The full PostgreSQL/Chromium suite passed 146 tests, including constrained exhaustive-search comparison, deterministic behavior, insufficient-alternative behavior, and event/portfolio union deduplication. Existing default-ranker behavior passed all regressions.

Private artifacts: `data/local/diversity-holdout-results.json`, `diversity-import-summary.json`, `diversity-research.md`, `diversity-selected.json`, and `diversity-stages.json`. The private runner `python -m data.local.run_fresh_holdout diversity` explicitly filters training and holdout event IDs. General CLI evaluation uses all eligible events within its requested dates, so it does not reproduce this selected cohort unless the database is restricted accordingly.
