# Recommendation freeze — December 17, 2026 UTC

Tuning stopped. Keep current exact-combo ranking as production default.
The authoritative timestamp and code/data hashes are in
[the frozen snapshot](../data/frozen/recommendations-2026-12-17.json).
The Git commit containing this document identifies the implementation revision.
No push or publication is authorized or performed.

Three frozen methods: current exact combo coverage/event count; Blade + Bit-only
shares; factored adaptive blend with k=3 and exact-training-report candidate gate.
The previous unfactored blend is superseded. None of these rankers can recommend
integrated or CX modular builds: all use supported conventional blade/ratchet/bit
combinations. Four imported integrated build observations are retained in storage
but cannot generate recommendations. The all-integrated fifth non-WBO edition
adds no conventional scoring entries.

The snapshot commits derived training combo/event incidence, event provenance,
catalog state, rules/search settings and implementation hashes. Training is the
fixed23 WBO events plus5 non-WBO editions:28 stored training events,27 contributing
conventional evidence. Date cutoff is December12 UTC. Later inspected WBO cohorts
are excluded from training. The user's supplied historical non-WBO JSON is
committed as research input only; it is not included in training.

Private inventories, database, raw captures and local evaluation artifacts remain
outside Git. Checksums identify the frozen local inventory profiles and import/
result artifacts. Retain those files locally to reproduce owner-inventory results.
The committed snapshot cannot reconstruct private owner quantities independently.

## Antigravity handoff

Collect verified3on3 tournament results held after the freeze, from several
different organizers. For date-only sources use **December18,2026 or later** so
events cannot overlap the December17 UTC freeze timestamp. Start with the complete
December18–31 window. Aim for at least10 qualifying events from at least5 organizers;
if fewer exist, extend by complete seven-day windows, keeping every eligible event
in each completed window.

Include every discovered event satisfying the rules below, whatever combos it
contains. Keep a discovery/exclusion log so incomplete reports and selection
coverage remain visible. Do not select based on similarity to our predictions.

- Require a traceable tournament identity, actual event date (not publication
  date), canonical source URL and identifiable organizer. Prefer organizer/official
  reports. Link corroboration for secondary reports and note unresolved details.
- Verify3on3 stage usage from source evidence. Record points, stadium, bracket,
  special restrictions and uncertainty where available; do not invent missing rules.
  Exclude other battle formats from eligible observations.
- Save reported placements and complete decks, including which stage they were
  used in. Winner-only reports are allowed but label their limited scope. Keep
  different divisions and same-day editions distinct. Distinguish a registered
  deck from a union of builds used in different matches.
- Preserve exact source strings and normalized Blade/Ratchet/Bit names. Mark
  integrated and CX modular parts explicitly; preserve unknown values rather than
  guessing. Do not invent a separate ratchet for an integrated build.
- Keep stable anonymous player identifiers within each event, enough to deduplicate
  entries without needing public player names. Avoid counting source reposts twice.

Put everything in a **new** local file, for example
`data/local/post-freeze-results-2026-12-18.json`, with source links and discovery
log. **Do not import it, run a ranker, or edit existing files.**

## One evaluation after collection

Validate the collected records, then run the three frozen rankers once with the
frozen training snapshot, part identities, inventories, rules and settings. Do not
add collected events to training. Use reported-combo coverage, combo/event support,
event hit rate and hindsight support; report paired event differences and organizer
coverage. Preserve all qualifying observations, including unsupported integrated
builds, and show their exclusion from conventional scoring explicitly.

Current production broad search still hits the candidate cap. Existing comparisons
use an explicitly labeled exact offline reported-candidate objective where a fully
reported trio proves equivalence. Blade + Bit-only unrestricted search can also
hit limits. Report such failures rather than silently pruning or changing settings
after outcomes are seen. No top-K heuristic is part of this freeze.

Without a clear, consistent gain on the independent batch, retain current ranking.
The next product improvement is broad-inventory search capacity, tested separately
from changes to evidence scoring.
