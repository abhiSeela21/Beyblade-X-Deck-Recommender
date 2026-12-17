# Blade + Bit experiment

Additional five-organizer evaluation is complete: [new uninspected-event
comparison](FACTORED-FRESH-HOLDOUT.md). Fixed blend and current select the same
decks across all five profiles and tie on all test metrics. Broad current is
evaluated offline against its exact objective, with exhaustive verification.

## Current revision: factored prior and reported candidates

December 16 revision after discussion: retain k=3 and replace the old marginal
prior with `core_share * global_ratchet_share`. Shares now use a common sample
space of distinct eligible exact-combo/event entries. Each exact build counts
once per event; marginal counts sum these entries across variants. Thus shares
sum consistently, although one event can contribute multiple builds. These are
not podium-player shares, and global ratchet transfer is an assumption to test.

Only exact builds with eligible training evidence can enter the adaptive-blend
deck. The optimizer accepts an explicit candidate-key set and returns
`insufficient_evidence` if no legal trio exists. A matching reported-only exact
control isolates scoring from the gate. Core-only retains its unrestricted
candidate universe but now uses the same combo/event counting unit. The original
diagnostic below used event incidence and must not be treated as a pure formula
ablation against this revision.

Reused four-event diagnostic (23 frozen training events):

| Inventory | Exact matches | Core matches | Fixed blend matches | Restricted exact control |
|---|---:|---:|---:|---:|
| Owner | 1 | 1 | 1 | 1 |
| Training top 4 | 2 | 1 | 2 | 2 |
| Training top 8 | 2 | 1 | 2 | 2 |
| Training top 12 | 2 | search limit | 2 | 2 |
| Broad catalog | blocked | blocked | comparison blocked | comparison blocked |

Fixed blend selects the same three-build sets as exact/control across the four
completed profiles. Owner core gets three combo/event hits from its one matching
combo; exact and blend each get one. No superiority is established. New output is
`data/local/core-factored-profile-results.json`; the old result file is preserved.
Core top-12 exceeds the node budget; broad comparison exits at its baseline's
candidate limit. Restricted search itself avoids the full Cartesian expansion,
but that does not establish full-catalog parity for the unrestricted methods.

The prospective window below remains pending. This revision is fixed before
accessing that window's combo results. Production recommendation defaults are
unchanged. The remainder records the superseded first experiment for provenance.

Protocol fixed December 16, 2026. Experimental evaluation only.

Three methods share the existing joint legal three-combo optimizer, candidate
universe, inventory quantities, and stable tie ordering:

1. Current exact-combo coverage, then distinct-event support.
2. Blade + Bit distinct-event incidence / eligible training events.
3. `w * exact + (1-w) * core`, with `w = n_exact / (n_exact + 3)`.
   Exact and core use the same event denominator. Scores use rational arithmetic.

An event counts once per exact combo and once per Blade + Bit pair, even when
multiple ratchets, stages, players or repeated rows occur. Anonymous player
grouping is unavailable in the stored evidence. These are event report frequencies,
not shares of podium decks or win rates. The denominator contains events represented
in eligible evidence, not every tournament on the calendar. All statistics are
computed after the chronological split from training rows only.

No recency, placement, Blade + Ratchet or role bonus is included. The experimental
scores are the primary deck objective; the baseline's exact-report coverage gate
is not imposed on them. Otherwise the core-only method could never fully test
borrowing evidence for unseen exact builds.

## Reused holdout diagnostic

Private runner: `data/local/compare_core.py`; output:
`data/local/core-profile-results.json`. Training is the previously frozen expanded
23-event set. The four December 12–13 placement-experiment events are reused.
This is development evidence, not independent validation. Fifty random baseline
trials are diagnostic context only; no parameter selection uses these results.

| Frozen inventory | Current exact matches / 3 | Core matches / 3 | Blend matches / 3 |
|---|---:|---:|---:|
| Owner | 1 | 0 | 0 |
| Training top 4 | 2 | 0 | 1 |
| Training top 8 | 2 | 0 | 0 |
| Training top 12 | 2 | 1 | 0 |
| Broad catalog | search limit | search limit | search limit |

Top-12 core has three combo/event hits from its one matching combo, versus two
for current exact. Metrics describe different aspects of recurrence; the small,
reused sample supports no general superiority claim.

The blend has a structural weakness: exact incidence cannot exceed core incidence.
For an unseen exact variant, n=0 and the score equals the full core incidence.
Adding exact observations can lower that score. It therefore favors unreported
ratchet variants. The implementation preserves the agreed formula so this behavior
is visible, rather than silently adding a corrective gate or changing the model.

The broad catalog remains blocked for all methods by the common 5,000-candidate
limit. Top-K pruning would change search and can remove a necessary disjoint combo;
it needs a separate search-quality experiment before any broad-profile conclusion.

## Prospective validation

Fresh validation remains pending. Previously inspected cohorts are excluded from
claims of new validation. Reserve December 17–23, 2026 UTC as the next test window;
freeze training at December 17 UTC and preserve the five inventory profiles and
k=3. Select the first five available reports in chronological date/event-ID order
from five distinct confirmed organizer accounts, with verified compatible 3on3
stages, before viewing their combo results. If fewer qualify, report the shortfall.
Do not backfill with inspected events or tune k from these results.

Record selections, source verification, training event IDs and predictions before
loading holdout combinations. Measure exact-combo matches, combo/event support,
events with a hit, and paired per-event differences. Also distinguish buildable
misses from inventory gaps. Report broad-catalog failure explicitly. This small
test measures report recurrence, not competitive performance.

CLI for an inventory CSV: `python -m app.cli evaluate-holdout PATH --cutoff
2026-12-17 --through 2026-12-23 --compare-core`. Only run after verifying and
importing the selected reports; the CLI itself does not verify freshness or sources.
