# Read-only Blade Meta API

`GET /api/meta/blades?window=1m&dataset=eligible&sort=share` exposes imported
reported-build statistics. It does not read inventory, write database records,
run recommendations, change scoring, or use the frozen evaluation pipeline.
For a single Blade, see the [Blade Details API](BLADE-DETAILS-API.md).

| Parameter | Allowed values | Default |
| --- | --- | --- |
| `window` | `1m`, `3m`, `6m`, `12m`, `all` | `1m` |
| `dataset` | `eligible`, `broader` | `eligible` |
| `sort` | `share`, `events`, `first_place_count` | `share` |

Invalid values return FastAPI's standard 422 `detail` list. Database failures use
the application's existing 503 `detail` message without SQL or credentials.
The route and query enums also appear in `/openapi.json`.

## Success response

The response is the `blade_statistics` object directly, without an envelope:

- `dataset`, `dataset_label`, `window`, `anchor_date`, `window_start`, `window_end`.
- `denominator_observations`, `denominator_definition`, `distinct_events`.
- `coverage`: `scope`, `total_events`, `by_status`, `by_source`,
  `window_events`, `window_sources`.
- `blades`: ranked rows with `part_id`, `name`, `normalized_name`,
  `configuration`, `system`, `aliases`, `observation_count`, `distinct_events`,
  `share_pct`, `first_place_observations`, `placement_known_observations`,
  `top_combos`, and `rank`.

Each top combo includes `combo_id`, ordered `components` (each has `role`,
`part_id`, `name`, `configuration`), `integrated`, `cx_modular`, `assembly_status`,
`observation_count`, `distinct_events`, `within_blade_share_pct`, and
`first_place_observations`. Return at most five complete builds per blade;
unsupported or incomplete layouts are omitted from `top_combos`, while their
observations remain in the reported-observation totals. Preserve the exact
component roles, including integrated two-part and CX/CX Expand builds.
Each top build's `events` includes source and stage citations for the report
rows in the selected dataset and window. See [Combo Finder](COMBO-FINDER-API.md)
for citation fields.

No qualifying observations returns HTTP 200 with `blades: []`, null date bounds,
and zero observation/event totals. Imported-event coverage may still be nonzero.

## Counting and dates

An observation row counts once; a repeated import does not create new rows.
Distinct event support is counted separately. Placement means finisher
association, not battle wins. The default dataset applies
`observation_eligible`; broader explicitly includes unverified or non-3on3 stages.

Relative windows cover the anchor date minus 30, 90, 180, or 365 days through the
anchor date, inclusively. They anchor to the latest qualifying imported event's
local calendar date (`Event.timezone`, falling back to UTC when unavailable).
Pending and unavailable events do not move that anchor. `all` begins at the
earliest qualifying event date. These explorer windows are separate from the
independent frozen evaluation collection window.

`coverage.by_status` and `coverage.by_source` describe all imported X events,
as stated by `coverage.scope`. `coverage.window_events` and `window_sources`
describe qualifying events in the selected dataset/window. These statistics do
not claim coverage of the whole competitive scene or independent organizers.

## File ownership and integration

Codex owns `app/main.py` and `tests/test_meta_api.py` for this API slice.
Antigravity owns `app/templates/index.html`, `app/static/app.js`,
`app/static/style.css`, and `tests/browser/test_meta_explorer.py` for the frontend.
Coordinate changes to `app/meta_repository.py` separately. Do not edit
recommendation code or frozen artifacts for this feature.

The API tests exercise real synthetic imports on SQLite/PostgreSQL, defaults,
filter errors, eligible/broader scopes, windows, sorting, event-local dates,
component layouts, database immutability, and unchanged recommendation results.
Blade Meta browser acceptance passed for frontend `dc3bdb5` and the fixes from
`990ff89`, now integrated on `main` without the automatic review loop. Tests cover
tab/hash navigation and browser Back/Forward, filters,
component details, proportional share bars, empty/error/retry states, stale
request ordering, and inventory preservation alongside existing recommendation
flows. Loading and failed filter requests clear previous summaries so old counts
cannot appear under new filters. All 512 main regression checks passed with PostgreSQL
and Chromium enabled, no skips and two dependency warnings.
The automatic-review loop and its six tests were excluded from this merge.

The visible in-app browser also passed an acceptance check with the owner's actual
CSV: Meta filters and integrated drawers, navigation without quantity changes,
inventory persistence after reload, and three owned-only decks within quantities.
No scoring or frozen artifacts changed. This acceptance covers the leaderboard
and its inline drawers.

Private coordination notes and an actual-local-database example response are
under `data/local/META-API-HANDOFF.md` and `data/local/meta-api-example.json`.
