# Next Codex chat handoff

## Start here

**Next deployment assignment — [Task 04.4, Google sign-in and private inventory sync](DEPLOYMENT-PLAN.md#remaining-deployment-tasks-by-chat).**
Start in a separate chat. Use the existing Firebase exchange and preserve the
guest copy when comparing inventories. Verify version conflicts, account
switching, lost responses and sign-out in two browser contexts.

### Task 04.4 inspection checkpoint

Task 04.4 is not implemented or verified. The hosted session exchange and
browser-only guest inventory exist; the account inventory UI and versioned
inventory endpoints currently belong to the separate LAN account system.
Hosted owners do not yet have inventory storage or inventory routes. The
hosted UI still needs Google sign-in, a guest/account comparison with
per-row choices, and isolation and recovery checks in two browser contexts.
No Task 04.4 browser or scratch PostgreSQL checks have been run. Resume this
task before advancing to Task 04.5; preserve LAN behavior and the guest copy.

### Task 04.3 passed locally

Commit `ca454e8` enabled the hosted Builder and Explorer with the
[guest API contract](HOSTED-STARTUP.md#guest-builder-and-explorer). The
browser omits credentials for guest calls. CSV preview matches existing
catalog parts, displays unresolved rows and requires confirmation before
replacement. The guest copy uses `deck-scout-guest-inventory-v1` in browser
storage. Clear removes that key, unresolved rows and displayed results.
The coverage strip shows the latest eligible event date.

Chromium used the configured HTTPS origin with in-process routing to the
hosted FastAPI app and synthetic PostgreSQL data. At 375 and 1440 pixels,
CSV cancellation, confirmation, reload, owned-only lineups, validation,
explanations, event and stage citations and clearing passed. Blade Meta,
Blade Details and Combo Finder preserved inventory across navigation.
An inventory of 192 parts produced 262,144 candidate combos. The search
returned an explicit capacity error, no partial lineups and intact quantities.

Anonymous access to private inventory, saved recommendations and desktop
routes returned 404. Session reads without a login returned 401. SQL checks
allowed only shared reads. A synthetic session cookie produced the same
guest results as an anonymous request. No inventory or recommendation
records were written. Full regression on disposable PostgreSQL 17.11 and
Chromium passed 657 tests with zero skips and two dependency warnings.
Ruff, JavaScript syntax, diff and staged secret checks passed.

No Task 04.3 blockers remain. Cost was $0. The Alembic head is
`92be643fa060`. No live services were contacted. Task files contain
synthetic inputs only. Keep sensitive data outside the repository, including
ignored paths. The separate Friday collection remains open.

### Task 04.2 passed locally

Commits `35dc6f9` and `81ad06d` added the hosted device table and Firebase
Admin exchange. The [session contract](HOSTED-STARTUP.md#hosted-session-exchange)
uses a five-minute pre-login CSRF cookie, a five-minute sign-in freshness
window and a seven-day opaque device cookie. Private requests recheck
membership, suspension and expiry. Private writes require the exact origin and
session CSRF token. Inventory and desktop routes remain closed.

The real Admin SDK verified locally signed synthetic tokens with synthetic
certificate and user responses. Wrong project, issuer, signature, provider,
tenant, stale or future authentication time, expiry, revocation and disabled
users were rejected. Tests also covered suspended owners, missing and incorrect
CSRF, duplicate origins, cookie flags, rotation, logout, expiry and operator
revoke-all across two devices with another owner isolated.

Disposable PostgreSQL 17.11 passed clean and seeded upgrades to
`92be643fa060`, replay, privilege and seed checks. The full suite passed
652 tests with Chromium, zero skips and two dependency warnings. Ruff, diff
and staged secret checks passed. The [rehearsal](HOSTED-POSTGRES-REHEARSAL.md)
documents the separate hash-pinned SDK installation and operator action.
The frozen lock is intact. No Task 04.2 blockers remain. Cost was $0.
Live migration, grants and real Firebase verification require separate approval.

### Task 04.1 passed locally

On `codex/hosted-seed-rehearsal`, commits `81f9b2e` and `d066b81` added
the hosted identity schema and resolver. Disposable socket-only PostgreSQL
17.11 passed clean and seeded upgrades from `24c815818fe2` to `7db28cb4051e`,
Alembic checks and replay. Catalog, evidence, LAN accounts, sessions and
hosted mappings survived replay. PostgreSQL rejected duplicate project and UID
pairs. The runtime registered an owner and could neither change policy nor
read LAN tables. Synthetic seed replay created zero shared rows.

The isolated FastAPI tests synchronized two registration requests before
insertion. Both received the same UUID and exactly one mapping persisted.
Tests covered missing projects, wrong projects, private acceptance, open
registration, suspension, restoration and isolation across UIDs, projects
and LAN accounts. The hosted factory retained its four public routes.
The full suite passed 648 checks with PostgreSQL and Chromium, zero skips and
two dependency warnings. Ruff, diff and staged secret checks passed.
See the [operator controls and rehearsal](HOSTED-POSTGRES-REHEARSAL.md#task-041-identity-controls).

There are no Task 04.1 blockers. The last verified Neon revision was
`24c815818fe2` in Task 03.2. Applying the new migration and grants requires
separate approval. Cost was $0. Firebase Admin exchange remains Task 04.2.

### Separate weekly operation

[Task 03.4, Friday WBO collection](DEPLOYMENT-PLAN.md#task-034-friday-wbo-collection)
remains open. The owner authorized the Mac schedule, live WBO reads and
local notifications. The first target is **December 25, 2026 at 9 a.m.
America/Chicago** (15:00 UTC). The December 24 check was early. The live
receipt and replay are pending. Keep this assignment open until all exit
checks pass.

### Friday collection checkpoint

The collector is in local commit `c78411d` on `codex/hosted-seed-rehearsal`.
The Mac user LaunchAgent `local.beybladex.friday` passed plist validation.
On December 24 at 17:52 CST, launchd showed one successful startup check,
the Friday 09:00 calendar trigger and RunAtLoad. The Mac uses America/Chicago.
The startup guard made zero WBO requests. The test notification command
returned zero at 17:52:06 CST and macOS logged the osascript connection.
Visual delivery remains unconfirmed. Check the first run's notification
alongside its receipt.

The private checkpoint under `data/local/friday-wbo/` records the last broad
discovery interval. The December 16 listing contained 100 distinct X events
on page 1 of 13, with 99 spanning December 2–15 UTC and a partial December 1
boundary. Earlier pages are incomplete across captures. The 53 reviewed
WBO reports in the private seed cover 45 of those 99 events. Targeted
December 20 captures leave December 16 onward unverified for discovery.
No prior complete report sweep was found.

Each sweep checks the full format 10 listing, including older reports and
late submissions. It uses 50 items per page, a 50-page cap and a two-second
delay before each request. It checks the first page again for drift.
The private directory contains raw JSON by digest, page and report
checkpoints, immutable review revisions, latest pointers and run receipts.
The receipt records exclusions, failures, missing IDs and the last successful
slot. The Mac calendar handles wake and RunAtLoad checks for missed Fridays
at login. A repeated invocation resumes a partial slot or skips a completed one.

The December 18–31 evaluation lane stays separate. Later dates remain in the
extension lane pending verification of the ten-event and five-organizer
targets across complete seven-day windows. Hold uncertain dates, unverified
stages, ambiguous builds, missing mappings and removals for review. Keep
reserved events out of production permanently. Stop at local review.

The focused WBO and capture suite passed 43 checks with one PostgreSQL
case skipped. Synthetic replay created zero duplicate candidates. Pagination,
missed Fridays, partial recovery, late reports, corrections and notification
failure were exercised. Ruff and staged secret checks passed.

After the target, inspect `data/local/friday-wbo/receipts/` and the agent log.
If due and incomplete, run `rtk proxy .venv/bin/python -m scripts.friday_wbo run`.
Check the coverage and unresolved IDs, then repeat the command and verify
the candidate count stays fixed. Verify the next calendar trigger with
`rtk proxy launchctl print gui/501/local.beybladex.friday`. Record the live
receipt, replay and notification evidence before closing Task 03.4.

## Completed deployment checks

Task 03.3 passed on disposable PostgreSQL 17.11. Two synthetic sources
produced 15 physical parts, 23 mappings, six builds, three events and nine
observations. Replay added zero shared rows and preserved the Explorer totals
and both recommendation profiles. The private candidate manifest covers 58
reviewed events and 519 observations. The [seed procedure](HOSTED-SEED.md)
requires separate approval and verified reuse rights before live transfer.
The [public release plan](DEPLOYMENT-PLAN.md#remaining-deployment-tasks-by-chat)
supersedes the private beta plan. Keep hosted private routes closed until the
identity and session checks pass. Keep LAN accounts isolated.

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

Follow the [deployment plan](DEPLOYMENT-PLAN.md) for public guest access,
Google sign-in, verified Friday updates, recovery and release checks.
Keep the [independent evaluation](FROZEN-EVALUATION.md) separate from launch.
The read-only agent, optional themes and sprites remain later work.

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
