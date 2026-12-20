# Combo Finder API

Read-only exploration of complete reported builds. These endpoints do not read or
change inventory, generate candidates, run a ranker, import evidence, or change
scoring/frozen artifacts. Part IDs are current application database IDs.

## Matching builds

`GET /api/meta/combos?part_id=1&role=blade&window=1m&dataset=eligible&sort=observations`

| Parameter | Values | Default |
| --- | --- | --- |
| `part_id` | Positive physical part ID | Required |
| `role` | `blade`, `ratchet`, `bit`, `lockChip`, `overBlade`, `assistBlade` | `blade` |
| `ratchet_id`, `bit_id` | Positive physical IDs of the stated kind | Unfiltered |
| `window` | `1m`, `3m`, `6m`, `12m`, `all` | `1m` |
| `dataset` | `eligible`, `broader` | `eligible` |
| `sort` | `observations`, `events` | `observations` |
| `limit` | 1–100 | 50 |
| `offset` | Nonnegative integer | 0 |

Filters combine with AND. A ratchet filter requires that exact separate component;
it does not match integrated ratchets or combined bits. Conflicting known primary
and secondary IDs yield an empty result. Unknown IDs return 404; wrong-kind IDs,
invalid enums or bounds, and a missing primary ID return 422. A known part with
zero matching observations returns 200, `combos: []`, and zero matching totals.
Database failures use the existing safe 503 `detail` response.

The response contains:

- `dataset`, `dataset_label`, `window`, `anchor_date`, `window_start`, `window_end`,
  and `coverage`, with the same semantics as [Meta](META-API.md).
- `filters`: all primary and secondary part filters; `part`: selected canonical
  part descriptor (`part_id`, `role`, `name`, `normalized_name`, `configuration`,
  `system`, `aliases`); `sort`.
- `dataset_observations`, `dataset_distinct_events`: all qualifying observations
  and events in the dataset/window, before part filtering, including incomplete
  builds. `complete_observations`, `excluded_incomplete_observations` partition
  those observations by supported assembly completeness.
- `denominator_observations`: complete reported observations matching ALL part
  filters before pagination; `denominator_definition` states this explicitly.
  `distinct_events` counts those matching events separately.
- `total_combos`, `limit`, `offset`, `has_more`, and `combos`.

Each combo contains `rank`, `combo_id`, `label`, ordered `part_ids`, and
`components` (`role`, `part_id`, `name`, `configuration`), plus `integrated`,
`cx_modular`, `assembly_status`, `observation_count`, `distinct_events`, `share_pct`,
`first_place_observations`, `placement_known_observations`, and deduplicated
public `events` citations. Each citation identifies the source namespace and its
event ID, the event-local date, the source URL, the stage verification URL and the
two stage battle types (null when unknown). Its `observations` list contains
`source_row_id`, `placement`, `first`, `finals`, and `eligible_3on3_stage` for
each report row in the selected scope. A row used in both stages still counts
once. An eligible row can include another use in a non-3on3 or unverified stage.
Layouts preserve conventional, integrated, combined-bit,
CX, CX Expand and source-confirmed Simple components without invented ratchets.
Unresolved/incomplete layouts are excluded, not converted to conventional builds.
These are reporting/completeness statistics, not current ownership, tournament
legality certification, battle wins, or performance estimates.

`share_pct` divides a combo's observation count by the full matching denominator,
not just the current page. Ranks also span the full match set. Observation sorting
uses descending observations, then events; event sorting reverses those criteria.
Ties use case-folded build labels, then combo ID. Repeated imports do not add rows;
distinct source observation rows each count once, including multiple reports in
one event. A shared event contributes once per combo's event count.

The date window is anchored to the latest qualifying event in the selected
DATASET, before filtering parts or completeness. Event-local dates and inclusive
30/90/180/365-day boundaries match Meta. A rarely reported part cannot move the
window back to its own last appearance. Broader reports remain explicitly labeled;
pending events never move the anchor. `coverage` covers all imported X events,
with separately scoped qualifying window events/sources; it does not measure
coverage of the entire competitive scene or independent organizers.

## All-imported part picker

`GET /api/meta/parts?role=blade&dataset=eligible`

Same role/dataset enums and defaults. Returns the all-imported dataset/window
metadata (`window: "all"`), complete/incomplete observation totals, complete-report
denominator and definition, `role`, and `parts`. Each part descriptor above adds
`observation_count` and `distinct_events`, counting only COMPLETE builds containing
that exact physical role. All physical parts in that role are included, even with
zero evidence; names/aliases are available for client-side search. Sort by
descending observations, then events, canonical name, ID. Empty catalog returns
200 with `parts: []` and null dates. Picker counts are all imported, independent
of the Combo Finder's selected window, and must be labeled that way.

Use three role requests for the combined CX picker. Use `/parts` when application
support metadata is also needed. Source-backed Simple classifications are projected
for the explorer without overwriting stored/frozen configuration markers.

## File ownership and verification

Codex owns `app/main.py`, `app/combo_repository.py`, `app/explorer_repository.py`,
`app/meta_repository.py`, API tests and this contract. Antigravity owns the template,
CSS, JavaScript and `tests/browser/test_combo_finder.py`. Verified integration from
`codex/combo-api` is now merged locally into `main`, preserving the builder and backend.
Antigravity resolved its old duplicate backend (`bda02d3`) in `ec5c5ad`; do not
reintroduce that superseded implementation or tests. The automatic review loop
stays excluded. See [next-chat handoff](NEXT-CODEX-HANDOFF.md).

Backend checks cover roles, assembly layouts, Simple projections, eligibility,
dates/anchors, observation/event denominators, replay, sorting, pagination, empty
results, wrong-kind/unknown IDs, safe database failures, database immutability and
unchanged recommendation lineups/evidence. Full core Combo Finder browser
acceptance passed with frontend `d0a99ea` and review fixes in `edbad75`: picker
search, primary/secondary filters, pagination, exact component rendering, Meta
links, loading/empty/error/retry and stale-response states, inventory preservation
and recommendations afterward. All 567 regression checks passed with PostgreSQL
and Chromium, no skips and two dependency warnings. Visible browser checks also
passed against actual imported reports and the current saved owner inventory.

Private coordination: `data/local/COMBO-API-HANDOFF.md`. No independent frozen
evaluation is part of this feature.
