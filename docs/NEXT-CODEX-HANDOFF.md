# Next Codex chat handoff

## Done

- Active branch: `codex/combo-api`. Backend commits: `cd968d5`, `6a8ebc2`,
  `187c3fc`. Builder integration: `adf9933`, applying only Antigravity `f01e6b3`.
- Combo Finder APIs work: `/api/meta/combos` and `/api/meta/parts`.
- Builder category pills/live counts, SVG sprites, and I/II/III component cards
  are integrated and verified. Existing Blade Meta remains functional.
- Full regression: **560 passed**, PostgreSQL and Chromium, no skips, two
  dependency warnings. Ruff lint/format, JS syntax and staged secrets passed.
- Visible browser acceptance imported the actual CSV, checked category filters,
  generated three owned-only decks within quantities, opened citations, navigated
  Meta and reloaded without inventory loss. Results were left open locally.

## Left

**The Combo Finder frontend is NOT built.** Antigravity confirmed this after its
handoff was read. There is no `#combos` tab or `test_combo_finder.py`; full Combo
Finder browser acceptance cannot be claimed. Antigravity should start a clean
frontend branch from current `codex/combo-api`, implement the contracted UI and
browser tests, then hand back exact commits/files for combined review/testing.

Its old `codex/antigravity-meta` contains duplicate backend `bda02d3` and obsolete
`tests/test_combo_repository.py`, using helpers removed by the shared-query
refactor. Those were deliberately NOT imported. Do not merge them over the working
backend. The completed builder work from that branch is already included.

## Decisions and files

- Scoring/frozen artifacts unchanged; no independent evaluation run. Keep private
  inventory and examples in `data/local/`. No push or main merge performed here.
- APIs are read-only. Date anchors precede part filtering; matching-observation
  denominators precede pagination. Preserve integrated/CX/Simple component roles.
- Codex owns `app/main.py`, `app/combo_repository.py`, `app/explorer_repository.py`,
  `app/meta_repository.py`, `tests/test_combo_api.py` and API docs.
- Antigravity owns `app/templates/index.html`, `app/static/app.js`,
  `app/static/style.css`, and new `tests/browser/test_combo_finder.py`.
- Read [API contract](COMBO-FINDER-API.md); coordination/examples are under
  `data/local/COMBO-API-HANDOFF.md`. Builder checks: `tests/browser/test_builder_ui.py`.
- Prefix shell commands with `rtk`; use `apply_patch`; tests before each logical
  commit; no pushes/history rewrites. Preserve unrelated `caveman/`.
- Verify runtime first: DB port 55432, local app port 8000. Use `.venv` tools and
  `TEST_DATABASE_URL` for isolated schemas. Main still lacks the Combo API branch.
