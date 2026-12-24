# Verified Combo Finder merged to main

Merged the completed `codex/combo-api` branch into local `main` at user request.
Automatic review-loop commit/files remain excluded; existing branches/history
are preserved. All 567 checks passed with PostgreSQL and Chromium, no skips and
two dependency warnings. Scoring/frozen artifacts are unchanged; nothing pushed.
Next milestone: read-only Blade Details API/panel with verified specs, KPIs,
complete builds and coverage-aware trends.

# Combo Finder frontend integration and full acceptance

Integrated the four frontend/test paths from Antigravity `d0a99ea`, preserving
the current backend, builder and handoff docs. Commit `edbad75` adds the `#combos`
tab, searchable role picker, exact secondary filters, dataset/window/sorting,
pagination, component sprites/citations and Meta inspection links. Review fixed
stale responses after role changes, old picker entries during loading/errors,
secondary filters carried into Meta links, silent filter failures and share-bar
minimum widths. Browser regressions reproduce and cover those failures.

All 567 checks passed with PostgreSQL/Chromium, no skips and two dependency
warnings. Ruff lint/format, JS syntax and staged secrets passed. Visible browser
acceptance checked alias search, pagination denominators, zero-evidence parts,
integrated/CX layouts, exact ratchet/bit filters, broader/all/event-sort views,
Meta links, Back/Forward, citations and recommendations. The current saved
inventory, including the user's recent addition, stayed unchanged through Finder
navigation and reload; all three generated decks stayed within owned quantities.
The old CSV was not reimported. Scoring/frozen artifacts are unchanged. Changes
remain on `codex/combo-api`, not main. [Next-chat handoff](NEXT-CODEX-HANDOFF.md).

# Builder UI integration; Combo Finder frontend still pending

Imported only Antigravity builder slice `f01e6b3` as `adf9933` on
`codex/combo-api`: category pills with live counts, catalog SVG sprites and
I/II/III recommendation component cards. No scoring changes. All 560 checks
passed with PostgreSQL/Chromium, no skips and two dependency warnings; Ruff,
JS syntax and staged secret checks passed. Visible actual-CSV browser acceptance
passed filters, three owned-only decks within quantities, citations, Meta
navigation and inventory persistence after reload.

Antigravity confirmed that the Combo Finder UI is not built. Its separate query
commit `bda02d3` duplicates the existing backend and imports old helper names;
that module and its tests were deliberately excluded. Start the frontend from
current `codex/combo-api` and use the published API contract. Full Combo Finder
browser acceptance is blocked on that UI. [Next-chat handoff](NEXT-CODEX-HANDOFF.md).

# December 19: Combo Finder API

Added read-only `GET /api/meta/combos` and `GET /api/meta/parts` on
`codex/combo-api`. Combo results preserve complete conventional, integrated,
combined-bit, CX/CX Expand and confirmed Simple layouts, with all six primary
roles, exact secondary filters, event/observation sorting and stable pagination.
All-imported picker counts include physical parts with zero evidence. Shared
explorer scope helpers preserve Meta eligibility and event-local dates. Anchors
precede part filtering; percentages use matching observations before pagination.
Unknown/wrong-kind IDs, incomplete layouts and database errors have explicit
handling. Scoring and frozen artifacts are unchanged.

All 558 checks passed with PostgreSQL and existing Chromium flows enabled, no
skips and two dependency warnings. Ruff lint/format passed. Actual-local-DB HTTP
smoke checks passed both endpoints for all six roles; examples remain private
under `data/local/`. Antigravity owns the frontend files and new Combo Finder
browser tests; full Combo Finder browser acceptance remains pending frontend
commits. [API contract and file ownership](COMBO-FINDER-API.md).

# Blade Meta frontend acceptance

Reviewed Antigravity frontend `eae8a87` and browser tests `dc3bdb5`, with verified
fixes from `990ff89`. Integrated the frontend and fixes on local `main` without
the automatic review loop; that work remains on its separate branch. No merge
conflicts. The Blade Meta
tab connects dataset/window/sort controls, explicit denominators and coverage,
complete conventional/integrated/CX component drawers, original SVG sprites, and
loading/empty/error/retry states. Review found and fixed browser history replacing
tab entries and stale summaries under changed filters; share bars are now
proportional, including combo shares. New browser regressions cover those fixes
and delayed older responses.

All 512 main checks passed with PostgreSQL and Chromium enabled, no skips and two
dependency warnings. The earlier 518-check branch run included six automatic
review-loop tests, excluded from main with that feature at user request. Ruff
lint/format, JS syntax and staged secret checks passed.
Visible in-app browser acceptance used the owner's actual CSV: Meta navigation
and reload preserved inventory, three recommendations generated, every deck used
only owned parts within quantities, and evidence drawers opened. Private
acceptance notes remain under `data/local/`. Scoring and frozen artifacts are
unchanged. Full Combo Finder and Blade details are deferred.

# December 17: read-only Meta API

Integrated Antigravity's reviewed Blade statistics query through `0f2633c` and
connected `GET /api/meta/blades`, with enum-validated window/dataset/sort filters.
The endpoint preserves eligible-stage rules, event-local dates, exact complete
component layouts, explicit coverage scope, and read-only database behavior.
Tests verify unchanged recommendations before and after Meta requests. Scoring,
frozen artifacts and evaluation remain unchanged.

All 505 checks passed with PostgreSQL and existing Chromium browser flows enabled,
no skips and two dependency warnings; Ruff lint/format passed. An actual-local-DB
API smoke check returned 200. The frontend is not integrated, so full Meta browser
acceptance is pending. Codex owns the API route/tests; Antigravity owns template,
CSS, JS and Meta browser tests. [Contract and integration checks](META-API.md).

# December 17: reproducible frozen evaluation pipeline

Added a separate offline collection schema/validator, immutable-input verifier,
isolated original-code workers, one-attempt receipt and metric reproduction.
Original Git bytes from `4ad327b` match the snapshot hashes; current formatting
differences are reported and bypassed. Predictions receive no held-out records.
Production search failures retain null metrics; certified offline diagnostics and
hindsight are separately labeled. Unsupported observations remain in event
denominators and every exclusion is visible. No database or frontend changes.

All 274 project tests plus 201 untracked local oracle checks passed (475 total),
with PostgreSQL and Chromium enabled, no skips and two dependency warnings.
Ruff lint/format passed. Real freeze/private checksums verified without ranking;
only fabricated temporary batches exercised evaluation. No real independent
evaluation or receipt was created, and frozen artifacts are unchanged.
[Commands, schema, receipts and frontend handoff](FROZEN-EVALUATION.md).

# December 17: Simple-ratchet application support

Enabled Simple ratchets and ClockMirage through application-only projections of
the catalog's `Simple` and `SimpleRatchetsOnly` flags. ClockMirage requires a
confirmed Simple ratchet and ordinary bit; standard ratchets and combined bits
are rejected. Other supported non-integrated blades can use Simple ratchets.
Scoring, exact evidence keys and all frozen classifications/evaluations remain
unchanged. Browser import, quantity persistence and results passed; legacy profile
exclusion is covered. All 238 project plus 201 untracked oracle checks passed
(439 total), with PostgreSQL/Chromium and two dependency warnings. Ruff and JS
syntax passed. The owner's inventory passed a separate live ownership/validation
acceptance check. [Sources, compatibility and limits](SIMPLE-RATCHETS.md).

# December 17: integrated and CX application support

Added separate verified and preview assembly profiles, complete 2–6-component
builds, integrated ratchet handling, CX/CX Expand component ownership, basic-chip
quantity accounting, metal-chip uniqueness and the Gravity/Eclipse restriction.
Inventory import, evidence loading, exact search, validation, saved results and
browser component displays now handle mixed decks. Scoring priorities are unchanged;
frozen models, rules, evaluation and training remain conventional and unchanged.

All 227 project checks plus 201 untracked oracle checks passed (428 total), with
PostgreSQL and Chromium enabled and two dependency warnings. Ruff lint/format and
JavaScript syntax passed. The owner's original December inventory passed a live
three-deck ownership/validation check, including integrated builds without invented
ratchets. Private acceptance reports and Antigravity research remain under ignored
local storage. Simple-ratchet compatibility remains out of scope.
[Profile, sources, API and limitations](ASSEMBLY-SUPPORT.md).

# December 17: full exact search with sparse evidence

Extended application capacity search to the complete supported Cartesian space
when the reported-candidate certificate cannot fill the requested results.
Coverage/event-support scoring and stable ties are unchanged; the frozen
evaluation optimizer is untouched. Full search has a 250,000-candidate ceiling
and a 200,000-work-unit budget, returning no partial decks on exhaustion.

The synthetic public catalog with zero evidence returned three unreported decks
over 183,612 candidates in about 0.9 seconds. Independent exhaustive enumeration
checks ordering across sparse evidence, ties and physical aliases. Endpoint tests
cover zero through four reported builds, and Chromium verifies mixed-evidence
alternatives. All 201 project tests passed with PostgreSQL/Chromium; an untracked
local oracle suite added 201 passing checks, for 402 in the workspace run. Ruff
passed; two dependency warnings remain. No holdout evaluation or scoring change.
[Proof and limits](SEARCH-CAPACITY.md).

# December 17: recommendation endpoint capacity integration

Connected the certified capacity path to `POST /recommendations`, preserving
exact-combo scoring and the original optimizer for frozen offline evaluations.
API tests cover broad CSV inventory import, three results, persisted metadata,
explanations and direct validation; Chromium verifies the full browser flow and
the sparse-evidence search-limit fallback. All 179 tests passed with PostgreSQL
and Chromium enabled, no skips and two dependency warnings. The existing local
PostgreSQL server was reachable outside the sandbox; initial sandboxed checks
had hidden it. Ruff lint and formatting passed. No private inventory, frozen data
or holdout results were changed.
[Current behavior and limitations](SEARCH-CAPACITY.md).

# December 17: initial opt-in broad-inventory capacity

Added a separate exact-combo capacity path with a full-top-k certificate: reported
candidate restriction is accepted only when every requested result is a fully
reported legal deck. The synthetic public-catalog check succeeds over 183,612
possible builds by searching 99 reported candidates, returning three decks with
supports 26/23/23. Production retains its candidate cap and frozen implementation;
no scorer changes, imports or holdout evaluations were performed. Independent
exhaustive checks verify ordered results and fallback cases.
Available regression checks passed 134 tests, with 39 PostgreSQL/browser checks
skipped and one dependency warning; new-file Ruff lint and formatting passed.
[Proof, limitations and repeatable check](SEARCH-CAPACITY.md).

# December 16: non-WBO normalization and import

Imported five Ai no Athlete Cup editions: fifteen winner-build observations,
including four integrated builds retained outside conventional scoring. Eleven
conventional observations extend frozen training to27 represented events. Replay
adds zero records and physical catalog metadata is unchanged. Exact and fixed
blend retain their prior deck sets across all five profiles and tie at1/3 combos,
1/5 events, one support. Broad current remains an offline exact-objective
comparison. [Normalization, protocol and artifacts](NON-WBO-IMPORT-COMPARISON.md).

# December 16: fixed blend on five additional organizers

Completed the frozen 23-training-event comparison on five previously uncaptured
reports, with 45 new observations. Exact and fixed factored blend select the same
deck sets across all five inventory profiles: both match 1/3 combos and hit 1/5
events. Larger inventories have an eight-support hindsight trio made entirely of
previously reported builds, versus one support for either ranker. Broad current
uses an exhaustively verified offline exact objective; its production candidate
limit persists. Production scorer unchanged. [Full report](FACTORED-FRESH-HOLDOUT.md).

# Placement/stage audit and fixed-score test — December 16, 2026

Audited all350 pre-experiment observations: complete podium placements and stage flags, but these represent overall finisher association and combo usage, not combo wins. Added an experimental3/2/1 podium tally capped by combo/event, using verified finals rows. Mixed-format Impulse is excluded from both paired22-event training sets. [Semantics, reliability limits, protocol, and results](PLACEMENT-EXPERIMENT.md).

On four newly verified reports, current and placement-aware scoring selected identical combo sets across all five frozen profiles. Owner matched1/3; other profiles2/3, with equal combo-event supports and per-event hits. Current23 context also tied. No weight tuning or default promotion followed. Halls' default Results panel was exposed incidentally after an initial tab-click timeout, limiting blinded-validation claims.

Imported37 observations across four events, three newly created and one previously pending; replay created zero records. Evidence coverage is40 events and387 stored observations. The full suite initially exposed an old registry-test assumption that every event verifies both stages; the test now checks evidence only for stages actually established, preserving unverified Counter-finals exclusion.

After that correction, all152 PostgreSQL/Chromium tests passed. Ruff and diff checks passed. Placement tally checks cover duplicate invariance, stage exclusions, invalid-placement rejection and event caps. Experiment outputs also independently reproduced ordered optimizer selections on every tractable profile for both objectives.

# Recent training expansion across fixed profiles — December 16, 2026

Added six browser-verified December5–6 events from six distinct listed organizers, respecting a November12–December11 training window. Counter finals at Impulse remain excluded. Training grew from seventeen to twenty-three eligible events. Synthetic inventory part IDs, catalog, scoring and ten-event holdout were frozen.

All five profiles retained their previous matched-combo, combo-event-support and event-hit counts. Broader training coverage did not change the selected three-combo sets. Broad catalog remains an offline exact-objective calculation because production exceeds the candidate cap. [Before/after results, provenance, freshness bounds, limitations and private artifacts](RECENT-TRAINING.md).

Imported six events and 63 observations, with seven Counter-finals-only observations excluded from evidence. Local totals are thirty-six events with eligible evidence and 350 stored observations. Replay created zero records and no catalog parts were added. Ranking/evaluation checks passed35 cases; stage/WBO/import checks passed43 cases. Production algorithm is unchanged.

# Multi-inventory audit — December 16, 2026

Audited owner inventory, training-top4/8/12 category profiles and the broad supported catalog using seventeen frozen training events and ten previously inspected test reports. Larger profiles increased buildable coverage but selected the same lineup and matched two of three combos. The broad production call hit its 5,000-candidate limit; a separately labeled exhaustive offline exact-objective calculation completed and reproduced production results on all four smaller profiles. Shared composition validation passed.

Buildable misses expose a generalization gap: a lower-count training-reported combo recurred in five test events but was ranked below a combo absent from all ten. Hindsight can increase larger-profile combo-event supports from nine to fourteen using only previously reported combos. This is diagnostic, not new quality validation. [Protocol, results, limitations, and private artifact paths](INVENTORY-PROFILES.md). No scoring or application code changes were made for this audit.

# Browser recovery and varied-alternative rerun — December 16, 2026

Browser stage controls and Event Info verified PSA Weekly 12/15 and Sundown #7 after direct access/search failures. They have different organizers, but Sundown's series is in training. PSA's default Results panel exposed podium combos incidentally; selection was not based on outcomes and the fixed method was retained. [Verification limitations and results](DIVERSE-ALTERNATIVES.md#browser-recovery-and-second-batch-results)

Current and varied portfolios tied at one matched combo for PSA and zero for Sundown. Cumulatively all five varied-alternative test events tie, with one distinct matched combo and two combo-event supports for both methods. Varied offers seven distinct combos versus five, without additional held-out coverage. Production ranking is unchanged.

Added two events and eighteen observations; eligible coverage is thirty events and 287 observations. Replay added zero records and no catalog parts were created. Existing evaluation/selection tests passed 35 cases. Detailed results and browser-review notes remain private.

# Varied alternatives and fresh comparison — December 16, 2026

Added `recommend_diverse` and opt-in `evaluate-holdout --compare-alternatives`. First choice remains identical, later choices retain reported-combo coverage and share at most one exact combo with each earlier choice. Each constrained selection uses the existing support objective. No app-default change was made.

On three untouched reports from new organizer accounts, current and diverse portfolios tied at one matched combo and one combo-event pair. Diverse offered seven distinct reported combos versus five; later training support fell from 13/13 to 12/11. Added variety did not improve fresh coverage in this batch. [Protocol, results, limitations and repeatability](DIVERSE-ALTERNATIVES.md)

Imported three events and thirty observations, bringing eligible coverage to twenty-eight events and 269 observations. Replay created zero records. Full PostgreSQL and Chromium suite passed 146 tests. Ruff checks and formatting passed.

# Missed-combination audit — December 16, 2026

The read-only audit reproduced the saved metrics for 17 training events and five previously evaluated reports. All positive-quantity inventory rows matched catalog parts. The conventional profile excluded one integrated configuration. Most distinct conventional holdout combos required unowned parts. All but one buildable holdout combo had exact training evidence, and several competed for the same parts.

The part-level ranker favored an unreported combo whose parts had stronger individual event counts. The displaced combo recurred in the fresh reports. The current ranker also missed a substitution with fewer training reports. Its top three alternatives shared a two-combo core and added no fresh matches beyond the first lineup.

The audit checked every triple of buildable holdout combos with the shared lineup validator. With hindsight, the best legal lineup raised distinct matches from two to three and combo-event pairs from five to six. Restricting the search to training-reported combos reached the same ceiling. These results measure headroom on known outcomes. The five reports became development data, and production scoring stayed unchanged.

The next experiment tested more varied alternatives on fresh reports. The audit also proposed separating unavailable parts, unsupported configurations and scoring misses in evaluation output. The detailed findings and read-only script remain private under `data/local/` in `MISSED-COMBO-AUDIT.md`, `missed-combo-audit.json` and `audit_misses.py`.

# Additional fresh organizer comparison — December 15, 2026

Tested two additional newly verified events from distinct new announcement accounts using the unchanged seventeen-event training set. Current versus part-level matches were 2 versus 1 at Dragoons Domain and 1 versus 1 at Spin for Initiative. Across all five fresh events, part-level has zero wins, four ties and one loss. Cumulative distinct matched combos are 2 versus 1; combo-event supports are 5 versus 4. This small sample supports retaining current production scoring. [Protocol, counts, limitations, and private artifact paths](FRESH-HOLDOUT.md)

Added 23 observations, taking eligible coverage to 25 events and 239 observations. One event was newly created and one previously pending event became verified; three pending records remain excluded. Replay added zero records, and no new catalog parts were created. Existing evaluation and optimizer tests passed 32 cases.

# Fresh-report comparison — December 15, 2026

Compared the unchanged current and part-level rankers against three newly verified reports selected before outcome capture. Trained only on the original seventeen pre-December-12 events and excluded the original test reports. Both methods matched one combo at Sage's, zero at Droolers, and one at One Up. Combined, both matched one distinct combo across two events. The batch provides no additional support for promoting part-level scoring. The production algorithm remains unchanged. [Fixed protocol, results, baselines, and limitations](FRESH-HOLDOUT.md)

Imported three events and 27 observations with no new catalog parts; replay created zero records. Cohort totals are 23 eligible events and 216 observations. Existing optimizer and evaluation tests passed 32 cases. Source registry and organizer mapping include the new reviews. Captures and private run artifacts remain ignored.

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
