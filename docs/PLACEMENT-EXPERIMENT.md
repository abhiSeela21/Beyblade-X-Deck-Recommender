# Placement and stage audit — December 16, 2026

Audit before a new test cohort: 350 stored observations across 36 reports. Placements are 118 first, 115 second and 117 third, with no null/invalid placements or missing stage flags. Usage flags are 257 both stages, 25 first only, and 68 finals only. Verified stage filtering retains 343 observations. Twenty-eight event/combo groups repeat; twenty-seven include different placements. Repeated rows cannot be independently summed without inflating support.

The [official WBO submission form](https://wc.worldbeyblade.org/) nests combos under placed players and separately marks First Stage / Finals usage. The [January 2026 WBO update](https://community.worldbeyblade.org/t/the-future-of-wbo-ranked-seasons-masters-more/18517) explicitly says reported combos need only have battled at least once; a reported combo may have lost. Placement is overall finisher association, not a combo's individual victory, usage denominator, win rate or stage-specific placing. The API-to-form mapping remains an interface-supported interpretation rather than a verified backend schema definition. This passes only an exploratory finisher-association gate, not a competitive-performance reliability gate. Captures preserve placement and booleans through database import, but public ranker evidence deduplicates combo/event and intentionally omits placement. Private audit output is `data/local/placement-audit.json`; source caveats are in `placement-semantics.md`.

## Fixed experiment protocol

Data supports only a narrow exploratory podium-association scorer. Before opening new test outcomes, fix weights first=3, second=2, third=1. Count only rows marked Finals at source-verified 3on3 finals. Aggregate the maximum placing weight once per exact combo/event, then sum across training events. Primary objective remains number of training-reported combos; secondary is this podium score. No additional recency, diversity or part-level signal is introduced.

Use the expanded recent training IDs in November12–December11, but exclude the mixed-format Impulse event from both methods. Both use the same remaining22 events. Also report conventional baseline23 as context, not the paired comparator. First-stage-only rows remain reporting evidence for primary coverage but give zero podium weight. Missing or nonpodium eligible placement aborts rather than being imputed.

Keep all five frozen inventories and catalog. The broad profile is scored by explicitly labeled offline enumeration of fully reported legal triples, preserving the exact objective and stable traversal tie order. Validate this enumeration against production optimizer on tractable inventories for both methods.

Select two to four previously uncaptured events dated December12–16 by canonical stage controls before reading outcomes, then evaluate identical held-out exact-combo recurrence metrics for both methods, with buildable coverage and per-event hits. Holdout placements never enter scoring. Report failures and retain all eligible selected reports. These are reporting-recurrence tests of one fixed exploratory weight setting, not competitive-strength predictions. Earlier inspected holdouts cannot establish a new gain. No application-default promotion is part of this experiment.

## New-report comparison

Four selected reports were available: [Deck the Halls](https://worldbeyblade.org/tournaments/3on3-deck-the-halls-bey-bash/), [Top Cut Toy Drive](https://worldbeyblade.org/tournaments/top-cut-toy-drive/), [Shark Adventures #11](https://worldbeyblade.org/tournaments/shark-adventures-11/), and [Semmes December13](https://worldbeyblade.org/tournaments/beyblade-semmes-12-13-26/). All have explicit 3on3 first/final stage controls. Their listed organizer accounts differ from each other. API metadata dates are December12–13. Titles, canonical URLs and stage labels are retained in the review registry. Selected IDs were absent from previous combo captures.

Deck the Halls' initial Event Info click timed out, leaving its default Results panel visible in the subsequent state read. Podium combos were incidentally exposed. Its candidacy and scorer settings were fixed earlier, no outcome-based filtering followed, and all four selected reports were retained. This limits claims of blinded validation. The other three were inspected on Event Info before capture. Earlier source searches also exposed incidental report snippets to the research agent, which were not opened or used in selecting this cohort.

| Frozen inventory | Buildable test combos / 27 | Current22 matched / 3 | Placement22 matched / 3 | Combo-event support, current / placement |
| --- | --- | --- | --- | --- |
| Owner | 8 | 1 | 1 | 1 / 1 |
| Top4/category | 6 | 2 | 2 | 2 / 2 |
| Top8/category | 17 | 2 | 2 | 2 / 2 |
| Top12/category | 18 | 2 | 2 | 2 / 2 |
| Broad catalog, offline exact objective | 26 | 2 | 2 | 2 / 2 |

The paired methods selected identical three-combo sets for every profile; only ordering changed in some cases. Current23 context gives the same test metrics. The owner profile hits only Semmes; each synthetic profile and the broad result hit Semmes and Top Cut, with no hits at Halls or Shark. Thus the placement score shows no observed coverage gain. This is one fixed 3/2/1 setting on a small selected cohort, not evidence that every possible outcome-aware model fails. No default was changed or weight tuned after results.

All tractable profile/method results matched independent exact enumeration, including the full ordered part-ID sequence. Broad production calls returned `search_limit`; reported broad results use offline enumeration, with three previously reported combos guaranteed feasible. The training cohort has22 events after excluding mixed-stage Impulse from both paired methods. All held-out data remains outside scoring, and duplicate training rows leave the capped weights unchanged.

Import added37 observations and three new event records; the fourth event already existed as pending. Replay created zero records and no catalog parts were added. Available verified evidence now covers40 events and387 stored observations, including the seven previously excluded Counter-finals-only records. Numeric organizer mapping covers32 events across28 accounts. Raw reports and private inventory remain ignored.

Private reproducibility: `data/local/compare_podium.py`, `podium-profile-results.json`, `podium-import-summary.json`, `podium-selected.json`, and `podium-stages.json`. Run `python -m data.local.compare_podium` with the local database environment. `app/domain/placement.py` supplies only the experimental capped podium tally; application ranking is unchanged.

Validation completed with152 PostgreSQL/Chromium tests passing, plus lint and diff checks. The registry regression was corrected to require labels for verified stages without assuming both stages are verified, preserving the mixed-format exclusion.
