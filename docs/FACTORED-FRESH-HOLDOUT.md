# Fixed blend: additional uninspected-event comparison

## Protocol

Predictions, 23 training-event IDs, training evidence, all five inventory profiles,
and scorer/search file hashes were frozen locally before viewing new event pages
or retrieving their combo reports. Blend k remains 3, factored prior remains
Blade + Bit share times global ratchet share, and blend candidates require exact
training reports. Scores use distinct exact-combo/event entries. The training set
is the previous fixed recent expansion, with no prior holdouts added to it.

This is a new uninspected historical test, not the previously reserved December
17–23 prospective window: on December 16 that window had not started. Candidates
were taken from current metadata among uninspected December 13–14 events, newer
than the December 12 training split. Selection was latest-first metadata discovery,
not the future window's chronological rule. All five metadata candidates verified
with eligible stage controls were retained. No selection used combo performance.

Five canonical pages showed different primary organizer accounts and explicit
3on3 first/final stages. Event Info was read after the initial page load. Default
Results showed player names/records and collapsed combo buttons; no combo detail
was expanded. Predictions were already frozen. Organizer diversity means distinct
accounts within this test, not a claim of organizer-disjoint training.

| Event | Canonical primary organizer | First / final stage |
|---|---|---|
| [InBEYsion December 14](https://worldbeyblade.org/tournaments/inbeysion-weekly-december-14th/) | MikaQT | 4-point Swiss / 7-point single elimination |
| [Brayan's Domain 2](https://worldbeyblade.org/tournaments/brayans-domain-2/) | thoubrayan | 4-point Swiss / 4-point single elimination |
| [EXL Solstice Week 7](https://worldbeyblade.org/tournaments/exl-i-solstice-week-7/) | arri | 5-point Swiss / 7-point single elimination |
| [Liga BBX S2 Expand](https://worldbeyblade.org/tournaments/ranked-s2-expand-13-12-2026/) | YuktorJJ | 5-point Swiss / 7-point single elimination |
| [Portland 47](https://worldbeyblade.org/tournaments/portland-trail-bladers-tournament-47/) | Chocolatepager | 5-point Swiss / 7-point single elimination |

InBEYsion's event-description body contains copied December 7 date text; canonical
header and API metadata both identify December 14. EXL lists registered finals
decks, own finish and two-point out-of-bounds; Portland lists own finish and
painted blades. These optional rules may affect recurrence and limit pooling.

## Search and measurement

Both methods use the shared joint legal-deck optimizer. All five profiles have
legal all-reported training trios. For current ranking, restricting enumeration
to training-reported builds therefore preserves the exact optimum: three reported
combos are the maximum possible first objective, and any unreported combo would
lose. The restricted search matches production order on the four tractable
profiles. On broad catalog the default API still returns `search_limit`; the
baseline result is explicitly an offline exact-objective comparison. Blend's
reported-only candidate search runs successfully on broad catalog. No top-K
heuristic pruning was introduced.

Metrics: reported-combo coverage (distinct selected combos recurring, out of
three), combo/event support (sum of distinct event hits for each combo), and event
hit rate (test events with at least one selected combo / available verified test
events). Hindsight optimizes against test reports only as an audit; it never feeds
training or prediction. A separate hindsight ceiling uses only training-reported
candidate builds. These measure reporting recurrence, not battle wins.

Private artifacts: `data/local/factored-fresh-predictions.json`, source manifests,
`data/local/factored-fresh-results.json`, and `data/local/factored_fresh.py`.

## Results

All five reports were available: 45 observations, 30 distinct eligible conventional
combos. Import created five event records and no parts; replay created nothing.
The full local dataset now contains 45 events with verified eligible evidence and
432 stored observations (seven mixed-event Counter-only observations remain
excluded). Organizer registry: 37 events across 32 numeric accounts. The five
test accounts are distinct; one already occurred in the registry.

Both rankers selected identical deck sets in all profiles. Each achieved one
matching combo out of three, one combo/event support, and one event hit out of
five (20%). Every paired per-event difference and all support deltas are zero.
This follows directly from identical predictions and is not evidence that the
scoring formulas are equivalent on other training sets or inventories.

| Profile | Buildable test combos | Already training-reported | Both support | All-build hindsight support | Training-reported hindsight support |
|---|---:|---:|---:|---:|---:|
| Owner | 9 | 4 | 1 | 5 | 4 |
| Training top 4 | 5 | 5 | 1 | 4 | 4 |
| Training top 8 | 16 | 10 | 1 | 8 | 8 |
| Training top 12 | 18 | 10 | 1 | 8 | 8 |
| Broad catalog | 30 | 11 | 1 | 8 | 8 |

Owner's one hit is Shark Scale 3-60 Free Ball at Liga; the other profiles' one hit
is Shark Scale 3-60 Narrow at Portland. Neither ranker hits InBEYsion, Brayan or
EXL. Owner's all-build hindsight reaches three matching combos across four events;
top-4 hindsight reaches two matching combos across three events; larger profiles
reach three matching combos across three events. The hindsight objective maximizes
combo coverage then support, not the number of distinct events hit.

The larger profiles' best hindsight trio uses Cobalt Dragoon 9-60 Elevate,
Wizard Rod 1-60 Free Ball and Meteor Dragoon 7-60 Level. All three already had
training evidence. This is a post-test diagnostic, not a proposed hand-tuned deck
or a basis for changing weights using these test events. The known-build ceiling
shows a ranking gap survives the reported-only gate.

Independent exhaustive enumeration verified both frozen objectives across all
five inventories. Four current-profile outputs matched production exactly;
broad current uses the justified offline objective described above. The fixed
blend's reported-only production search succeeds on all five.

Conclusion: the fixed blend prevents unsupported recommendations but adds no
coverage on this additional sample. Keep the current production scorer. Additional
training splits or inventory profiles that cause the methods to disagree would
be more informative than more test events scored by these identical predictions.
Any new comparison should be fixed before another independent outcome set is read.

[Training-only attributes and targeted miss analysis](FACTORED-GAP-AUDIT.md).
