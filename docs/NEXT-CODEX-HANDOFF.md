# Next Codex chat handoff

## Start here

**The base app is complete.** The verified product baseline is local `main` at
merge `08261fa`. The next work is operating and validating tournament ingestion
with a fresh reviewed batch. Check the current Git status, tracking ref and
worktrees before editing. Follow [AGENTS.md](../AGENTS.md) for working rules
and the historical research record.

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

## Left

- **Tournament ingestion.** Rehearsals covered replay. The next acceptance
  case is a genuinely new or corrected production batch outside the reserved
  independent evaluation window. Use a supported source and the manual
  [ingestion workflow](TOURNAMENT-INGESTION.md).
  1. Capture and normalize into a new file under `data/local/`. Verify the
     canonical event and stage sources, event-local date and timezone, stable
     source IDs, placements, and exact reported components. Keep uncertain
     stage and assembly fields explicit.
  2. Run `review-snapshot` and reconcile its expected additions, changes,
     removals, eligibility and assembly status with the source. Review a
     correction against the complete report before approving any removed rows.
     Apply with `import-snapshot` after operator review and authorization.
  3. Verify the resulting counts and source/stage citations in the Explorer,
     and replay the same snapshot to confirm zero duplicate report rows.
     Confirm that unverified stages remain in broader reports and that the
     recommendation scoring formula stays fixed.
- **Independent evaluation.** The frozen rankers still await a verified complete
  post-freeze batch. Read the [freeze protocol](RECOMMENDATION-FREEZE.md) for
  collection and [runner guide](FROZEN-EVALUATION.md) for validation, the
  once-only receipt, and report verification. Recheck the date and timezone
  before giving collection instructions. Keep collected evidence, receipts and
  owner profiles under `data/local/` and preserve the frozen training snapshot.
- **Optional polish.** Theme changes and sourced sprites remain outside the
  completed base app. Verify asset reuse rights before adding a sprite pack.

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
