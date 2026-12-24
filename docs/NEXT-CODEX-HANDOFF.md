# Next Codex chat handoff

## Start here

**Next assignment — Task 04.1, hosted identity and membership.**
Do this task only. The [deployment plan](DEPLOYMENT-PLAN.md#remaining-deployment-tasks-by-chat)
defines its exit check and gives each later task a separate chat.

Task 03.3 passed on disposable PostgreSQL 17.11. Two synthetic sources
produced 15 physical parts, 23 mappings, six builds, three events and nine
observations. Replay added zero shared rows and preserved the Explorer totals
and both recommendation profiles. The private candidate manifest covers 58
reviewed events and 519 observations. The [seed procedure](HOSTED-SEED.md)
requires separate approval and verified reuse rights before live transfer.
Task 04.1 uses synthetic identities and additive migrations on scratch
PostgreSQL. Keep hosted private routes closed and LAN accounts isolated.

Task 03.2 passed on Neon Free in Oregon at $0/month. The direct operator
applied Alembic head `24c815818fe2` on PostgreSQL 17.12. The hosted runtime
passed verified TLS, permission, two-client pool capacity and reconnect
checks. Both synthetic rows were removed and all 11 application tables
were empty. The operator holds separate direct and pooled credentials in
macOS Keychain. See the [Neon connectivity results](NEON-CONNECTIVITY.md).

Task 03.1 passed on disposable, socket-only PostgreSQL 17.11. Alembic upgraded
an empty database and a seeded catalog baseline (`d2e9e4522dce`) to
`24c815818fe2`. Repeating the upgrade from the seeded current head preserved
catalog, evidence, account and session rows. The direct operator owned the
schema and its objects. The separate runtime login read the seven allowlisted
tables and was denied application DDL and shared writes. Default grants and
both `alembic check` runs passed, as did 624 regression tests with PostgreSQL and
Chromium. See the [role matrix and rehearsal command](HOSTED-POSTGRES-REHEARSAL.md).
The owner’s LAN database was outside the rehearsal.

Phase 1 account and budget checks and Phase 2 hosted packaging are complete.
The hosted entry point and Docker target were verified in `b014ef6` and
`78154c9`. Phase 2 passed 624 tests and started locally with synthetic provider
settings. The default image serves only the landing page, static assets and
process health. The local Compose target has its own startup.

Budget is **$0**. Follow [AGENTS.md](../AGENTS.md), including `rtk` shell prefixes,
tests before commits, and no push without authorization. Firebase setup,
Render deployment, real data transfer and EC2 remain
later assignments. Preserve the exact-combo ranker and the local LAN account
behavior. Record credentials and private data only in their approved private
locations.

## Historical local app handoff

The local base app was verified at merge `08261fa`. The notes below record
that checkpoint. Check current Git status, tracking ref and worktrees before
acting on historical details.

Antigravity has a separate `codex/next-ui-polish` checkout at
`data/local/worktrees/next-ui-polish`. Its Blade Details bookmark branch tip
`2fad763` was integrated as `08261fa`.
Confirm the user's assignment and Antigravity's current commits before taking
frontend work. For a review, inspect that branch in its worktree, rerun the
relevant Chromium checks, and report findings before an authorized integration.

## Done

| Product slice | Integrated commits and result |
| --- | --- |
| Blade Meta and Combo Finder | `0973aa6` integrated the read-only Explorer and Builder UI. Both browse imported reports with dataset and date-window filters. Finder supports all six physical roles, secondary filters, aliases, zero-evidence parts, citations, and pagination. |
| Blade Details | Backend `a6a3030`, frontend `9753a5d`, and stale-response and dataset-badge fixes `ca4d123`. The endpoint and panel show sourced specs and aliases, scoped KPIs, complete builds, and weekly and monthly reporting coverage. |
| Builder inspection | `5bc3457` added inspection from Combo Finder. `0b7a5f3` added Blade Details actions for the single Blade and each complete build using the same view. Inspection moves focus to its heading, shows exact part IDs and ownership, and updates after a successful catalog retry. |
| Explorer bookmarks | `9680644` stores filters in URL fragments. `#meta` restores dataset, window, sort and open Blade. `#combos` restores selected physical role and part, search, dataset, window, secondary filters, sort and page. Default links still work. Search typing updates the current history entry, and filter, selection and page changes create navigable entries. A stale page is clamped to the last matching page. |
| Blade Details bookmarks | `08261fa` merged bookmark serialization and restoration (`68b15ed`) and the in-flight request fix (`2fad763`). `#blade/<id>` links can restore the Blade, dataset, date window, rank sort and trend interval. Interval-only history reuses the current request or cached response. |
| Tournament report ingestion | `0b10037` added local capture-to-snapshot preparation and transaction-backed review for WBO and Ai no Athlete Cup reports. `e54b92e` added source and stage citations per report row in Blade Meta, Combo Finder and Blade Details. Both source replays were rehearsed against the local database with zero added or removed report rows. |

The full suite on the combined checkout for `08261fa` passed **600 checks**
with PostgreSQL and Chromium, with zero skips and two dependency warnings.
Ruff lint and format, JavaScript syntax, diff and staged secret checks passed.
The visible app restored a non-default Shark Scale bookmark on reload and
restored both Blades and all settings when navigating Back/Forward between
Shark Scale and Glory Valkyrie. Every saved quantity matched before navigation,
after history traversal and after a Builder reload. Earlier visible checks
covered Blade Meta and Combo Finder bookmarks, inspection with exact physical
parts, and three owned-only lineups.

### Verified production import

YBE x Neo – Baes With Blades #1 (WBO `130595`, source event `1376`) took
place December 11, 2026 in Edmonton, before the independent evaluation window
opened December 18. The snapshot used the organizer's scheduled 6:30 p.m.
Edmonton start and preserved the WBO list API's original Toronto timestamp
in its raw metadata. [Official WBO report](https://worldbeyblade.org/tournaments/ybe-x-neo-baes-with-blades-1/)
and [organizer announcement](https://community.worldbeyblade.org/t/ybe-x-neo-baes-with-blades-1/21723).

- Approved import run `60` added one tournament, nine observations and four
  exact build records, with zero new catalog parts and zero removals. The nine
  rows comprise six conventional, two integrated and one CX Expand build.
- PostgreSQL totals after import and replay were **53 events, 456 observations,
  and 220 exact build records**. The eligible Explorer dataset contained
  **51 events and 449 observations**.
- Verified source and stage citations for all nine rows in Combo Finder and
  Blade Details and for the six rows shown in Blade Meta's top-build lists.
  Each row cited the WBO event and reported both 3on3 stages, with 5-point
  Swiss first and 7-point single elimination in finals.
- Replay run `61` created zero event, observation, build or catalog records.
  The event and all observation IDs matched before and after replay. The approved
  snapshot, rehearsal, and verification receipt are under
  `data/local/ingestion/baes-with-blades-130595/`. Scoring and the frozen
  evaluation inputs were unchanged.

Two subsequent approved WBO batches added seven events and 63 observations.
Runs `62` and `64` applied them, and replays `63` and `65` created zero
duplicate rows. Combo Finder and Blade Details date, source, and stage
citations matched all 63 rows. The latest verified local checkpoint was
**60 events, 519 observations, and 242 exact build records**, with **58 events
and 512 observations** in the eligible Explorer dataset. Private receipts are
under `data/local/ingestion/wbo-dec10-11-five/` and
`data/local/ingestion/wbo-dec06-holiday/`.

## Post-base-app roadmap

1. **Maintain tournament evidence.** Use the reviewed ingestion workflow.
   Review changes before applying each batch, then verify source and stage
   citations and confirm that replay creates zero duplicates.
   [Ingestion guide](TOURNAMENT-INGESTION.md).
2. **Complete the independent evaluation.** The frozen rankers still await a
   complete verified post-freeze batch across several organizers. Recheck the
   date and timezone before giving collection instructions. Keep the batch out
   of production training, validate it, and run the three frozen methods once.
   Retain the current exact-combo ranker as the production default unless the
   independent results establish a consistent improvement. Keep collected
   evidence, receipts, and owner profiles under `data/local/`.
   [Freeze protocol](RECOMMENDATION-FREEZE.md) · [Runner guide](FROZEN-EVALUATION.md).
3. **Add accounts and cross-device inventory.** Implement sign-in, private
   inventory ownership, server-side saving, and synchronization. This gives a
   user the same saved inventory across devices.
4. **Prepare hosting.** Choose the smallest architecture that supports the
   app, database, authentication, backups, and monitoring. The previously
   discussed AWS services remain a proposal. Resolve the hard $0 constraint
   before starting AWS implementation.
5. **Integrate a read-only agent.** Give it access to the signed-in user's
   inventory, recommendations, legality results, and cited tournament evidence.
   Start with questions such as “Why this deck?” and “What can I build with
   this Blade?” The existing ranker and legality validator remain authoritative.
6. **Polish for release.** Improve onboarding and product presentation, then
   consider theme options and part sprites with documented reuse rights.

## Decisions to carry forward

- Keep the exact-combo ranker as the production default. Explorer work reads
  imported evidence, and Builder inspection reads saved quantities by physical
  part ID. The regular inventory view retains its filters after inspection.
- Event-local dates and dataset-level anchors determine reporting windows.
  Blade Meta and Details share leaderboard rank rules. Finder denominators
  count all matching complete reports before pagination. Preserve integrated,
  CX, CX Expand, and Simple roles, including layouts without a separate ratchet.
  Period coverage labels describe the available reports. Placement counts
  describe finisher association.
- Integrate future work on top of current `main`. The duplicate Blade Details
  backend `b037313`, the parallel inspection implementation `1186602`, and the
  automatic review-loop branch remain outside the integrated history. Keep the
  API contracts and research protocols in tracked `docs/`. Keep private
  handoffs, captures and inventory data in ignored `data/local/`.

## Files and verification

| Area | Files |
| --- | --- |
| Explorer and Builder frontend | `app/templates/index.html`, `app/static/app.js`, `app/static/style.css` |
| Explorer API | `app/main.py`, `app/explorer_repository.py`, `app/meta_repository.py`, `app/combo_repository.py`, `app/blade_details_repository.py` |
| Tournament ingestion | `app/cli.py`, `app/imports/snapshot.py`, `app/imports/review.py`, `app/wbo/mapping.py`, `data/verified_stages.json`, `tests/test_imports.py`, [operator guide](TOURNAMENT-INGESTION.md) |
| API contracts | [Blade Meta](META-API.md), [Combo Finder](COMBO-FINDER-API.md), [Blade Details](BLADE-DETAILS-API.md) |
| Tests | `tests/test_meta_api.py`, `tests/test_combo_api.py`, `tests/test_blade_details_api.py`, `tests/browser/test_meta_explorer.py`, `tests/browser/test_combo_finder.py`, `tests/browser/test_blade_details.py`, `tests/browser/test_builder_ui.py` |
| Private coordination and examples | `data/local/BLADE-DETAILS-HANDOFF.md`, `data/local/blade-details-api-examples.json`, `data/local/COMBO-API-HANDOFF.md` |

At this checkpoint PostgreSQL accepted connections on port 55432 and the app
responded at `http://127.0.0.1:8000/health`. Use the same app origin for saved
inventory acceptance. Recheck both services when resuming. Run PostgreSQL
tests with `TEST_DATABASE_URL=postgresql+psycopg://scout@127.0.0.1:55432/scout`
and use `rtk proxy .venv/bin/python -m pytest -q --run-browser` for the full suite.
Browser tests use isolated profiles, so the visible saved-inventory check is a
separate verification step.
