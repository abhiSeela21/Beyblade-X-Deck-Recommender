# Next Codex chat handoff

## Start here

Tournament ingestion and Explorer provenance are integrated on local `main`.
Check the current Git status, tracking ref and worktrees before editing. Follow
[AGENTS.md](../AGENTS.md) for working rules and the historical research record.

Antigravity has a separate `codex/next-ui-polish` checkout at
`data/local/worktrees/next-ui-polish`. It was clean at `68b15ed` when checked.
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
| Tournament report ingestion | `0b10037` added local capture-to-snapshot preparation and transaction-backed review for WBO and Ai no Athlete Cup reports. Blade Meta, Combo Finder and Blade Details show source and stage citations per report row. The [ingestion guide](TOURNAMENT-INGESTION.md) explains correction review and keeps independent batches separate. Both source replays were rehearsed against the local database with no new or removed report rows. |

The full suite at `9680644` passed **590 checks** with PostgreSQL and Chromium,
with zero skips and two dependency warnings. Ruff lint and format, JavaScript
syntax, diff and staged secret checks passed. After the fast-forward to
`9680644`, the visible app verified reload and Back/Forward across both
Explorer tabs, including changed filters and Blade selections, Finder page two,
secondary filters, and a Blade-to-ratchet selection change. Every saved inventory
quantity matched before and after. Earlier visible checks also verified both
Blade Details inspection actions, integrated layouts, and three owned-only
recommended decks. Use the existing browser collection for any future live check.

The ingestion and provenance regression passed 598 checks with PostgreSQL and
Chromium, with zero skips and two dependency warnings.

## Left

- **Product work.** Blade Details filter bookmarks are in Antigravity's
  `codex/next-ui-polish` checkout, pending separate integration. Optional items
  include theme polish and sourced sprite assets with documented reuse rights.
- **Independent evaluation.** The frozen rankers still await a verified complete
  post-freeze batch. Read the [freeze protocol](RECOMMENDATION-FREEZE.md) for
  collection and [runner guide](FROZEN-EVALUATION.md) for validation, the
  once-only receipt, and report verification. Recheck the date and timezone
  before giving collection instructions. Keep collected evidence, receipts and
  owner profiles under `data/local/` and preserve the frozen training snapshot.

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
