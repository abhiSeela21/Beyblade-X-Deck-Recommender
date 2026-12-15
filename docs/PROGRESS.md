# Scoring variant comparison — December 15, 2026

Added opt-in `--compare-variants` evaluation using fixed settings selected before the run. Recency uses a 14-day half-life with weights rounded to millionths. Organizer diversity counts distinct known announcement accounts per combo. Both preserve reported-combo coverage as the first scoring priority. Part-level evidence maximizes the sum of per-part distinct training-event counts, with exact-combo support breaking ties. Each method uses the shared constrained optimizer. The app's default scoring remains the current ranker.

The twenty-event cohort, inventory, disjoint windows, organizer exclusions, 500 random trials and seed 0 were retained. Each cell below gives matched combos out of three, followed by combo-event support in parentheses.

| Test window UTC | Current | Recency | Organizer diversity | Part-level evidence |
| --- | --- | --- | --- | --- |
| November 29–December 4 | 0 (0) | 0 (0) | 0 (0) | 1 (2) |
| December 5 | 1 (1) | 1 (1) | 1 (1) | 1 (1) |
| December 6–11 | 2 (4) | 2 (4) | 2 (4) | 2 (4) |
| December 12–13 | 1 (1) | 1 (1) | 1 (1) | 1 (1) |

In the organizer-exclusion comparison, the current ranker, recency and diversity obtained equal-weight mean matched-combo fractions of 0%, 11.11%, 26.67%, and 16.67%. Part-level evidence achieved 16.67%, 11.11%, 26.67%, and 16.67%. Its earliest-window mean combo-event support per tested event rose from 0 to 0.5. Other windows tied on both metrics.

The observed gain is confined to one window. The same cohort has already been inspected repeatedly, settings cover one choice per variant, and organizer account coverage is incomplete. These results support further testing of part-level evidence on new reports before a production scoring change. The original ranker and baseline metric outputs exactly matched the saved preceding run. Full variant outputs are in ignored `data/local/variant-results.json`.

The full PostgreSQL and Chromium suite passed 142 tests. An additional exhaustive-search regression subsequently passed for optional experimental scores and raw evidence counts, alongside all 24 domain tests. The variant regression verifies recency and account weighting can change selections, duplicate reports preserve scores, and held-out account metadata has no effect on training scores. Ruff lint and formatting passed.

# Disjoint windows and organizer generalization — December 15, 2026

Added `--disjoint-windows` and `--organizers` to the existing read-only evaluator. Training expands chronologically. Each event contributes to one test window. The additional account comparison removes the tested organizer's earlier events, excludes events with unknown accounts, and averages results equally across tested accounts. The reviewed mapping in `data/verified_organizers.json` covers nineteen events and sixteen accounts. Sweaty Sundays #15 (134983) remains excluded from the account comparison because its announcement account is unconfirmed.

The twenty-event, 189-observation cohort was evaluated with 500 random trials and seed 0. All dates are UTC.

| Test window | Training / test events | Ranked matches out of 3 | Part popularity | Random mean matches out of 3 |
| --- | --- | --- | --- | --- |
| November 29–December 4 | 5 / 4 | 0 | 0 | 0.110 |
| December 5 | 9 / 3 | 1 | 1 | 0.114 |
| December 6–11 | 12 / 5 | 2 | 0 | 0.132 |
| December 12–13 | 17 / 3 | 1 | 1 | 0.102 |

Stable ordering matched zero combos in every window. Removing same-account history and averaging matched-combo fractions equally across accounts produced the following results. These fractions divide matched combos by three for each account before averaging.

| Test window | Tested accounts | Ranker | Part popularity | Random |
| --- | --- | --- | --- | --- |
| November 29–December 4 | 4 | 0% | 0% | 1.57% |
| December 5 | 3 | 11.11% | 11.11% | 1.27% |
| December 6–11 | 5 | 26.67% | 0% | 1.31% |
| December 12–13 | 2 | 16.67% | 16.67% | 1.40% |

No accounts were skipped for insufficient training in this run. The ranker's advantage over part popularity is concentrated in December 6–11. Results vary across the other windows. The small selected cohort, announcement-account grouping, retrospective catalog and inventory, and previously inspected reports limit generalization claims. Metrics measure exact-combo recurrence in reports. Detailed outputs are in ignored `data/local/generalization-results.json`.

The full suite passed 141 tests with PostgreSQL and Chromium enabled. Regression checks cover disjoint window boundaries, removal of same-account history, exclusion of unknown accounts, and equal weighting across accounts. Ruff lint and formatting passed.

# Different-organizer imports and comparisons — December 15, 2026

Imported LLT Open Locals, Sundown Showdown, Dran's Den, and Battle City Clash, adding four new series and 37 observations. The local cohort now has twenty eligible events and 189 observations. Each import replayed with zero extra source parts, events, or observations. The four announcement accounts differ from each other and from the twelve confirmed existing accounts. [Sources, author audit, and coverage](SOURCES.md#different-organizer-november-batch--december-15-2026)

The largest series' event share fell from 25% to 20%. The top two series' combined share fell from 37.5% to 30%. The date window remains November 22–December 13 UTC. Author checks cover nineteen of twenty event announcements, with sixteen distinct accounts confirmed.

All four cutoffs, the December 13 endpoint, 500 random trials per split, and seed 0 were retained for the rerun.

| First holdout date UTC | Training / holdout events | Ranked matches out of 3 | Stable baseline | Part popularity | Random mean matches out of 3 | Ranked combo-event support |
| --- | --- | --- | --- | --- | --- | --- |
| November 29 | 5 / 15 | 2 | 0 | 2 | 0.328 | 2 |
| December 5 | 9 / 11 | 2 | 0 | 1 | 0.272 | 6 |
| December 6 | 12 / 8 | 2 | 0 | 1 | 0.214 | 5 |
| December 12 | 17 / 3 | 1 | 0 | 1 | 0.102 | 1 |

The ranker ties part popularity on matched-combo count in the first and latest splits and exceeds it in the two middle splits. In the first split, part popularity has three combo-event supports compared with the ranker's two. Respectively, 3%, 1.8%, 0.8%, and 10.2% of random lineups match or exceed the ranker's matched-combo count. The holdout windows overlap and the cohort remains selected, so these results leave generalization unresolved. The comparison measures reporting recurrence using the current catalog and owner's inventory.

Detailed outputs and import/replay counts are in ignored `data/local/diverse-holdout-results.json`. The existing provenance, capture/replay, CLI, and holdout checks passed 35 tests with PostgreSQL enabled for this batch. Post-import checks passed for all twenty registry entries, each new event's observation eligibility and rendered citations, and the series concentration counts.

# Older November imports and comparisons — December 15, 2026

Imported four source-verified November events, adding 40 observations. The local cohort now has sixteen eligible events and 152 observations across November 22–December 13 UTC. Each capture replayed with zero additional source parts, events, or observations. [Organizer sources and selection](SOURCES.md#older-november-cohort--december-15-2026)

Reran the December 5, 6, and 12 cutoffs and added November 29 to use the earlier reports as training. Dates and settings were fixed before inspecting the new evaluation results. All holdouts end December 13 UTC, with 500 random valid lineups per split and seed 0.

| First holdout date UTC | Training / holdout events | Ranked matches out of 3 | Stable baseline | Part popularity | Random mean matches out of 3 | Ranked combo-event support |
| --- | --- | --- | --- | --- | --- | --- |
| November 29 | 2 / 14 | 2 | 0 | 1 | 0.306 | 3 |
| December 5 | 5 / 11 | 2 | 0 | 1 | 0.272 | 6 |
| December 6 | 8 / 8 | 2 | 0 | 1 | 0.214 | 5 |
| December 12 | 13 / 3 | 1 | 0 | 1 | 0.102 | 1 |

Respectively, 2.4%, 1.8%, 0.8%, and 10.2% of random lineups matched or exceeded the ranker's number of matched combos. The ranker exceeded part popularity on that metric in the first three splits and tied it in the latest split. The windows overlap, the earliest training window contains two events, and recurring organizer series are represented repeatedly. These descriptive comparisons measure exact-combo recurrence in a selected cohort using the current catalog and private inventory. Generalization and tournament performance remain unestablished.

Detailed cohort IDs, import/replay counts and evaluation outputs are in ignored `data/local/older-holdout-results.json`. The existing source-provenance, capture/import replay, CLI and holdout tests passed 35 cases with PostgreSQL enabled before the batch. All sixteen registry entries passed provenance parsing after the update. Live application checks confirmed the four new events' observation counts, stage eligibility, and rendered event and organizer citations.

# Legacy links and rerun holdouts — December 15, 2026

Added shared legacy event URL resolution to capture mapping and stage-provenance matching. Recognized Thread paths resolve against the original WBO host and require an embedded ID matching the captured WBO event ID. Raw links are preserved. Regression checks cover malformed paths, external hosts, mismatched IDs and stage URLs, unverified-stage exclusion, citations, and duplicate-free import replay.

Imported the previously reviewed November 29 Rippers Riot II capture after refreshing its organizer announcement. The cohort now contains twelve eligible events and 112 observations across November 29–December 13 UTC. Replay created zero extra records. [Source review and URL behavior](SOURCES.md#legacy-event-links-and-november-evidence--december-15-2026)

Reran the original two splits and added a December 5 cutoff to use the November event as training. All holdouts end December 13 UTC. Random trials remain 500 per split with seed 0.

| First holdout date UTC | Training / holdout events | Ranked matches out of 3 | Stable baseline | Part popularity | Random mean matches out of 3 | Ranked combo-event support |
| --- | --- | --- | --- | --- | --- | --- |
| December 5 | 1 / 11 | 1 | 0 | 0 | 0.272 | 5 |
| December 6 | 4 / 8 | 1 | 0 | 0 | 0.214 | 4 |
| December 12 | 9 / 3 | 1 | 0 | 1 | 0.102 | 1 |

Adding the earlier report changed the selected lineup. The ranker now matches one later-reported combo in each split, with that combo appearing in multiple held-out events in the first two splits. Respectively, 25.4%, 20.6%, and 10.2% of random lineups matched or exceeded its number of matched combos. These are descriptive comparisons within the selected cohort. The windows overlap, and the earliest split trains on one event. Performance generalization remains unresolved. Detailed results are in ignored `data/local/legacy-holdout-results.json`.

The full suite passed 139 tests with PostgreSQL and Chromium enabled, with two dependency deprecation warnings. Ruff lint and formatting passed. The live evidence routes also passed checks for twelve-event coverage, all nine November observations' eligibility, and rendered legacy and organizer citation links.

# Expanded evidence and holdout baselines — December 15, 2026

Expanded the source-verified cohort to eleven eligible events and 103 observations across December 5–13 UTC. All four additions replayed without duplicate records. [Verification sources and interpretations](SOURCES.md#expanded-evaluation-cohort--december-15-2026)

The evaluator now compares the production ranker with stable ordering, part popularity from distinct training events, and 500 randomly sampled valid lineups using seed 0. It reports random means, ranges, and fractions matching or exceeding the ranker. The cutoff dates below were chosen before examining the expanded evaluation results. Both splits end December 13 UTC.

| First holdout date UTC | Training / holdout events | Ranked lineup matches out of 3 | Stable baseline | Part popularity | Random mean matches out of 3 |
| --- | --- | --- | --- | --- | --- |
| December 6 | 3 / 8 | 1 | 0 | 0 | 0.214 |
| December 12 | 8 / 3 | 0 | 0 | 1 | 0.102 |

For the December 6 split, 20.6% of random lineups matched or exceeded the ranker's one matched combo. For December 12, 100% matched or exceeded its zero. The holdout windows overlap. The mixed results and short, selected cohort leave generalization unresolved. All methods measure exact-combo recurrence in reports using the current catalog and owner's inventory.

The full suite passed 124 tests with PostgreSQL and Chromium. New regressions cover future-report exclusion, duplicate-event handling, deterministic random draws, trial limits, multiple CLI cutoffs, and preservation of all database table counts during evaluation. Detailed results are in ignored `data/local/expanded-holdout-results.json`.

# Chronological holdout — December 15, 2026

The `evaluate-holdout` command calls the production ranker twice with the same local inventory and current WBO base rules. The evidence-ranked run uses reports from before the UTC cutoff. The baseline disables evidence and uses the stable tie order. The comparison checks each top lineup against exact three-part combos in later source-verified reports. Repeated observations within an event count once per combo-event pair.

The first local run used four December 6 events for ranking and three December 12–13 events for evaluation, with a December 12 cutoff. The evidence-ranked lineup contained three combos supported by five earlier combo-event pairs. The held-out reports contained 23 distinct conventional combos, eight of which the inventory could build. The evidence-ranked lineup and the baseline each matched zero of their three combos in the later reports.

This retrospective run uses the current catalog and private inventory. Seven selected events over eight calendar days are too few to estimate how the ranker generalizes. The outcome concerns repeat combo reporting and leaves tournament performance unmeasured. [Run the evaluation](../README.md#evaluate-rankings-on-later-events)

# Evidence expansion — December 15, 2026

Added and imported two organizer-verified 3on3 events. The local demo now has seven eligible events and 63 observations, with four pending event records. Each new capture replayed with zero extra source parts, events, or observations. Ranking evidence includes both organizer citations. The full suite passed 115 tests with PostgreSQL and Chromium enabled. [Sources and coverage](SOURCES.md#verified-3on3-evidence-update--december-15-2026)

# UI polish complete — December 15, 2026

Paused after the UI fixes at the owner's request. The demo passed in Chromium at desktop and mobile widths using the owner's actual inventory, with three reported combos, five total combo-event supports, and passing WBO base composition checks. CSV import, persistence after reload, expandable citations, and the evidence page all worked. Sampled text met 4.5:1 contrast. Local screenshots are under ignored `data/local/ui-review/`.

The full suite passed 115 tests, including 17 Chromium checks, with two dependency deprecation warnings. The [README](../README.md#browser-testing-and-design-tools) has the repeatable browser commands. The UI fixes are in `3dd3c7e`.

# UI polish pause checkpoint — December 14, 2026

Paused at the owner's request after the error-recovery browser milestone. Resume only on their word.

Completed this session:

- Added opt-in Playwright workflows against fresh temporary SQLite databases and explicitly synthetic event fixtures. Tests never use the owner's inventory or application database and block external HTTPS requests.
- Refined the existing green-and-cream interface with larger quantity controls, more readable copy, keyboard skip links, focusable catalog scrolling, and distinct successful composition results.
- Verified collection, ranked results, and evidence pages at 320, 375, 640, 768, and 1440 pixels. Fixed the illustration's mobile/tablet overflow.
- Added persistent inventory and build feedback, connection retry, loading states, quantity limits, result-heading focus, and rejection of build responses when inventory or rule profile changed during the request.
- Seventeen Chromium checks passed, including import/persistence, real HTTP ranking/citations, preview disclaimers, invalid CSV recovery, empty and unsupported inputs, keyboard navigation, connection/build failures, and changes during a pending build. The fixture's tournament evidence is fabricated for isolated tests; production ranking still uses imported source reports.
- The complete suite passed 115 tests with PostgreSQL and Chromium enabled, with two dependency deprecation warnings. Ruff lint/format and JavaScript syntax checks passed. No dependencies or paid services were added.

Next short goal:

- Finish the visual/contrast pass on real rendered results. Impeccable's detector still flags small metadata text and low-contrast decoration. Review actual text contrast, including unsupported-part labels. Preserve the current palette and identity; palette/font taste warnings alone do not require a redesign.
- Recheck the owner's local demo inventory flow and capture desktop/mobile result screenshots under ignored `data/local/ui-review/`.
- Update README browser commands and the test count after final verification. Run `rtk proxy .venv/bin/pytest tests/browser -q --run-browser --tracing retain-on-failure --screenshot only-on-failure --output data/local/browser-test-results` for browser checks. Installed Chromium is selected from `data/local/playwright-browsers` automatically unless `PLAYWRIGHT_BROWSERS_PATH` is already set. Ordinary pytest runs explicitly skip browser checks.

Session commits so far: `1b5152e` (three browser workflows), `72489c1` (responsive layout and keyboard polish). The following commit contains the error-recovery work and this checkpoint. The unrelated untracked `caveman/` checkout remains untouched.

# Evidence-ranking checkpoint — December 14, 2026

The evidence-ranking and base WBO 3on3 deck composition milestones are complete. The verified profile is documented in [WBO-RULES.md](WBO-RULES.md).

Completed:

- All five organizer-verified 3on3 events are imported. The local database has 45 observations across five eligible events; four other known event records remain pending and excluded.
- Each of the four additional captures was replayed successfully with zero extra parts, events, or observations.
- The owner's actual inventory generates lineups with three reported combos and nonzero event support. Detailed inventory and recommendation output remain private under ignored local storage.
- The app is running at `http://127.0.0.1:8000`. The browser shows evidence-ranked results, per-combo counts, expandable event citations, and stage-verification labels/links.
- The lineup builder and direct validator share the verified profile for conventional WBO catalog parts. The app shows the profile ID, rulebook link, and review date. Unmatched or unsupported parts can be excluded from validated lineups.
- The full suite passed 98 tests with PostgreSQL enabled. Chromium verified the local inventory flow, the base composition result, and the evidence score for the top lineup.
- Dependencies remain isolated in `.venv`. Captures, database files, private inventory, and credentials remain outside Git. No paid services are enabled.

Requested tooling setup:

- Added Playwright's Python pytest integration to the development dependency group and lockfile. Chromium binaries live under ignored `data/local/playwright-browsers`; an isolated headless launch and DOM assertion passed.
- Installed Impeccable into the personal Codex skills directory from upstream revision `f62fb69834780a3794a15656a1121ed51e915c05`. The skill becomes available on the next chat turn. No automatic hooks or product redesigns were initiated.

Remaining project milestones:

- Extend composition checks to modular and integrated configurations and event-specific optional rules. Physical inspection remains an event judge's responsibility.
- Expand the selected evidence cohort with traceable stage verification and coverage reporting.
- Evaluate ranking quality on a chronological holdout before making quality claims.
- Confirm reuse/redistribution terms before publishing captured datasets.
- AWS and model-backed explanations remain later work under the hard $0 budget.
