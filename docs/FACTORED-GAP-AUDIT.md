# Training-only audit of the additional five-event misses

Audit reference: frozen December 12 UTC split, 23 training events. Outcomes are
from the five-report test in [the comparison](FACTORED-FRESH-HOLDOUT.md). Only the
last column below uses test outcomes. No scorer was changed or retuned.

## Deck comparison

| Inventory | Selected by both rankers | Best hindsight deck restricted to training-reported builds |
|---|---|---|
| Owner | Wizard Rod 1-60 Hexa; Shark Scale 3-60 Free Ball; Sieg Superion 9-60 Kick | Wizard Rod 1-60 Free Ball; Shark Scale 3-60 Low Rush; Aero Pegasus 7-60 Rush |
| Top 4 | Wizard Rod 1-60 Hexa; Aero Pegasus 1-50 Rush; Shark Scale 3-60 Narrow | Wizard Rod 1-60 Free Ball; Shark Scale 3-60 Narrow; Aero Pegasus 1-50 Rush |
| Top 8, top 12, broad | Same selected deck as top 4 | Cobalt Dragoon 9-60 Elevate; Wizard Rod 1-60 Free Ball; Meteor Dragoon 7-60 Level |

Hindsight keeps the original coverage-first objective. Owner and top-4 hindsight
have only two test-matching combos, so their third combo is a legal filler and
may differ under another stable tie order. It should not be interpreted as a
test success. Exact and blend differ in presentation order, not deck membership.

## Attributes

Organizer column is confirmed distinct numeric accounts **+ number of events
whose organizer is unknown**. Unknown events are not assumed independent. Recent
columns count distinct combo/event appearances in November 28–December 11 (14d)
and November 21–December 11 (21d). Placements are the best placing per eligible
combo/event, deduplicated across rows. They describe finisher association; they
do not establish that the combo won its battles. Best placement bins sum to the
event count. Unverified/mixed-stage observations are excluded.

| Combo | Training events | Organizers + unknown events | Last 14d / 21d | First–last training date | Best 1st / 2nd / 3rd | Test event support |
|---|---:|---|---|---|---|---:|
| Wizard Rod 1-60 Hexa | 12 | 8 + 3 unknown | 11 / 12 | Nov 22–Dec 6 | 7 / 5 / 0 | 0 |
| Aero Pegasus 1-50 Rush | 7 | 3 + 2 unknown | 6 / 7 | Nov 22–Dec 6 | 5 / 1 / 1 | 0 |
| Shark Scale 3-60 Narrow | 7 | 6 + 1 unknown | 7 / 7 | Nov 29–Dec 6 | 6 / 0 / 1 | 1 |
| Shark Scale 3-60 Free Ball | 3 | 3 + 0 unknown | 3 / 3 | Nov 29–Dec 6 | 0 / 3 / 0 | 1 |
| Sieg Superion 9-60 Kick | 3 | 2 + 0 unknown | 1 / 3 | Nov 22–Nov 29 | 2 / 1 / 0 | 0 |
| Wizard Rod 1-60 Free Ball | 9 | 6 + 3 unknown | 7 / 9 | Nov 24–Dec 6 | 4 / 4 / 1 | 3 |
| Cobalt Dragoon 9-60 Elevate | 3 | 2 + 1 unknown | 3 / 3 | Dec 5–Dec 6 | 1 / 0 / 2 | 3 |
| Meteor Dragoon 7-60 Level | 1 | 0 + 1 unknown | 1 / 1 | Dec 5 only | 0 / 0 / 1 | 2 |
| Shark Scale 3-60 Low Rush | 2 | 1 + 1 unknown | 1 / 2 | Nov 24–Dec 5 | 2 / 0 / 0 | 1 |
| Aero Pegasus 7-60 Rush | 1 | 1 + 0 unknown | 1 / 1 | Dec 5 only | 1 / 0 / 0 | 0 |

## Implications for the proposed hypotheses

- **Recency:** Cobalt and Meteor are newly observed in December 5–6 training
  events. This supports investigating a recent-emergence hypothesis. But selected
  Hexa and Narrow also last occur December 6, and Hexa has a greater fraction of
  reports in the latest 14 days than the missed Wizard Free Ball. Every listed
  combo's reports are within 21 days. A 21–30-day half-life is not a demonstrated
  solution to the main Wizard substitution, and six-week-old accumulation does
  not describe this training cohort. The frozen set contains no December 7–11
  events; recency cannot recover evidence that was never collected.
- **Organizer concentration:** Aero 1-50 Rush has three of seven events from one
  known organizer, one each from two others, and two unknown. Sieg has two of
  three from one account. Hexa and Narrow are broadly represented across confirmed
  accounts; this is not a general one-shop inflation pattern. Known diversity
  alone still favors Hexa (8) over Wizard Free Ball (6), and Narrow (6) over
  Cobalt (2). Resolve unknown accounts before interpreting diversity differences.
- **Placement:** Raw 3/2/1 event-capped tallies are Hexa31 versus Wizard Free
  Ball21, Aero18 versus Cobalt5, Narrow19 versus Meteor1. Missed combos are not
  collectively stronger in first-place association. Increasing podium weight
  has no clear support here and would favor several already-selected builds.

The factored blend assigns higher training scores to Hexa (0.06486), Narrow
(0.03352) and Aero1-50 (0.03201) than Cobalt (0.01475) or Meteor (0.00343).
Wizard Free Ball (0.04867) scores well but conflicts with Hexa's blade/ratchet.
Choosing it changes which bit and ratchet are available for the rest of the deck.
Identical legal optima demonstrate agreement on these inventories; they do not
prove statistical collinearity of the two scoring functions.

The strongest supported next investigation is training coverage immediately
before the cutoff and the emergence of low-count builds, with organizer identity
completion. None of the three proposed weighting changes is established by this
table. If recency is tested, fix one half-life on chronological development
splits and reserve another unseen outcome set for final evaluation. These five
events are now error-analysis/development data and cannot validate a fix chosen
from this table. Previously tested recency, diversity and placement variants also
failed to establish improvement; a new experiment needs a concrete difference
in protocol or evidence, not just another weight sweep.

Private reproducible audit: `data/local/audit_factored_gap.py` and
`data/local/factored-gap-audit.json`; assertions reconcile every event count with
its placement bins. All attribute queries are filtered to frozen training IDs;
the test support column is calculated separately.
