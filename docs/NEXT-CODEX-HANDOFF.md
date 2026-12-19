# Next Codex chat handoff

## Done

- Active branch: `main`; the verified `codex/combo-api` branch is merged locally
  at user request, with automatic review-loop code excluded. Nothing pushed.
  Backend: `cd968d5`, `6a8ebc2`, `187c3fc`;
  builder UI: `adf9933`; verified Combo Finder frontend/fixes: `edbad75`.
- Combo Finder APIs and `#combos` frontend are implemented. Antigravity resolved
  its duplicate backend in `ec5c5ad`; only frontend/test paths from `d0a99ea` were
  integrated here, preserving current backend and handoff docs.
- Picker search/aliases/zero-evidence parts, all primary roles, secondary filters,
  dataset/window/sort, pagination, exact component sprites, citations, Meta links,
  empty/error/retry states, and inventory preservation passed acceptance.
- Review fixed old responses after role changes, stale picker entries, filters
  carried into Meta links, silent secondary-filter failures, and minimum-width
  share bars. Delayed-response/error regressions cover these cases.
- **567 checks passed**, PostgreSQL and Chromium, no skips, two dependency
  warnings. Ruff lint/format, JS syntax and staged secrets passed.
- Visible browser checked real imported reports and CURRENT saved inventory,
  including the user's recent addition (old CSV was not reimported). Finder
  navigation and reload preserved quantities; three generated decks used only
  owned parts within quantities. Results were left open locally.

## Left

- Core Combo Finder acceptance is complete. Full Blade Details (endpoint, specs,
  KPI panel, coverage-aware trends) remains a larger planned milestone.
  The user explicitly reserved that implementation for the next Codex chat;
  no Blade Details code was started during this merge.
- Finder-to-builder inspection/highlighting links, selected-part bookmark state,
  verified image assets and optional dark theme are not implemented. Inspection
  must never silently add inventory. Rank deltas/trend claims need coverage rules.
- Automatic review-loop changes remain excluded. Never replace the current backend
  with old `bda02d3`. Preserve the existing feature branches and history.
- Independent frozen evaluation still waits for a verified complete batch. Do
  not run real evaluation or remove receipts as part of product UI work.

## Decisions and files

- Read-only exploration; scoring/frozen artifacts unchanged. Date anchors precede
  part filtering; matching denominators precede pagination. Keep exact assembly
  roles, including integrated/CX/Simple; reporting/placement are not battle wins.
- Frontend: `app/templates/index.html`, `app/static/app.js`, `app/static/style.css`.
- Backend: `app/main.py`, `app/combo_repository.py`, `app/explorer_repository.py`,
  `app/meta_repository.py`. Tests: `tests/test_combo_api.py`,
  `tests/browser/test_combo_finder.py`, `tests/browser/test_builder_ui.py`.
- Read [API contract](COMBO-FINDER-API.md). Private examples and coordination live
  under `data/local/COMBO-API-HANDOFF.md` and `data/local/combo-api-example-*.json`.
- Prefix shell commands with `rtk`; use `apply_patch`; test before each logical
  commit; no pushes/history rewrites. Preserve unrelated `caveman/`.
- Verify runtime first: DB port 55432, local app port 8000. Use `.venv` tools and
  `TEST_DATABASE_URL` for isolated schemas. Do not assume old sessions survive.
