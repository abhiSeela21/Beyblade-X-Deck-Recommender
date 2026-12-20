# Blade Details API

`GET /api/meta/blades/{part_id}?window=1m&dataset=eligible&sort=share` returns a
read-only view of a physical Blade and its imported reports.

| Parameter | Values | Default |
| --- | --- | --- |
| `part_id` | Positive application part ID | Required |
| `window` | `1m`, `3m`, `6m`, `12m`, `all` | `1m` |
| `dataset` | `eligible`, `broader` | `eligible` |
| `sort` | `share`, `events`, `first_place_count` | `share` |

Unknown IDs return 404. Wrong-kind IDs and invalid parameters return 422.
Database failures use the existing safe 503 response. Known blades with zero
reports return 200.

## Response

- `dataset`, `dataset_label`, `window`, `anchor_date`, `window_start`,
  `window_end`, `denominator_observations`, `denominator_definition`,
  `distinct_events`, and `coverage` use the [Blade Meta](META-API.md) scope.
- `blade` contains `part_id`, `name`, `normalized_name`, `configuration`,
  `system`, `aliases`, `ratchet_integrated`, `simple_ratchets_only`,
  `cx_modular`, and `source_url`. Configuration is the application's projected
  classification. Specs and display aliases come from the imported WBO catalog
  record. Missing source-backed values are null (aliases use an empty array).
  Inventory lookup spellings are excluded. No weight or release date is sourced
  by the current catalog.
- `rank_scope` contains `sort` and `ranked_blades`. `window_stats` contains
  `rank`, `observation_count`, `distinct_events`, `share_pct`,
  `first_place_observations`, and `placement_known_observations`. Rank is the
  same ordinal rank as Blade Meta for the selected filters. A blade with zero
  reports is unranked (null). Share divides by all reports in the window,
  including unresolved builds. Zero observations give 0% when the denominator
  exists. A zero denominator gives null share.
- `all_imported_stats` contains `observation_count`, `distinct_events`, and
  `first_observed_event_date` across all dates in the selected dataset. Label
  the date “First observed in imported data” and show the dataset scope.
  The date is an event-local calendar date or null.
- `build_breakdown` contains `denominator_observations`,
  `denominator_definition`, `complete_observations`,
  `excluded_incomplete_observations`, and `builds`. Its denominator is all
  window observations for this Blade, including unresolved layouts. The list
  includes every supported complete reported build, ordered by descending
  observations, descending event support, then combo ID. Entries contain
  `combo_id`, `label`, ordered `part_ids` and `components` (each with
  `role`, `part_id`, `name`, `configuration`), `integrated`,
  `cx_modular`, `assembly_status`, `observation_count`, `distinct_events`,
  `within_blade_share_pct`, `first_place_observations`, and
  `placement_known_observations`, and `events` with row-level source and stage
  citations as in [Combo Finder](COMBO-FINDER-API.md). Integrated builds omit a
  separate ratchet where applicable. CX/CX Expand preserve all roles, and a source-confirmed
  Simple ratchet is labeled `simple` on its component.
- `trends` contains `minimum_distinct_events`, `minimum_observations`,
  `weekly`, and `monthly`. Each point contains `start_date`, `end_date`,
  `partial_period`, `observation_count`, `distinct_events` (Blade support),
  `denominator_observations`, `denominator_distinct_events` (dataset support),
  `share_pct`, and `coverage_status`. Periods are calendar weeks starting
  Monday or calendar months, clipped to inclusive window bounds. Gaps are emitted
  as `no_reports` with null share. Periods with reports are `sparse` below
  either 2 dataset events or 10 dataset observations, and `sufficient` otherwise.
  These thresholds label descriptive reporting coverage. They do not establish
  comparability, significance, direction, or performance. Sparse points retain
  their observed share for disclosure. An empty dataset yields empty series.

One observation row counts once. Distinct-event support deduplicates event IDs.
Placement is finisher association. The window anchors to the selected dataset
before Blade or completeness filtering. Dates, eligibility and coverage follow
Blade Meta. All percentages are rounded to one decimal place.

## Ownership

Codex owns backend query modules, `app/main.py`, API tests and this contract.
Antigravity owns the template, CSS, JavaScript and Blade Details browser tests.
The endpoint uses imported reports and catalog metadata and does not use the
recommendation or frozen evaluation pipelines.
