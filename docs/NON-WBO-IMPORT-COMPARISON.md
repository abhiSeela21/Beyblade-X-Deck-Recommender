# Five non-WBO reports imported and compared

Completed December 16, 2026. Source: [Ai no Athlete Cup organizer
register](https://bblovea.netlify.app/record/), supported by its [regular
rules](https://bblovea.netlify.app/) and [night rules](https://bblovea.netlify.app/night/).
The five editions are 54-1/54-2 (November29),55 (December5), and night3-1/3-2
(December8). Independent verification supplied by the user matched the normalized
decks and integrated configurations.

## Normalization and import

Imported five source-namespaced events and fifteen winner-build observations.
Twenty-three source-part mappings reuse existing physical catalog parts; no
physical parts or catalog metadata changed. Replay added zero mappings, events
or observations. The reviewed host is bound to `ai-athlete-cup`, and cannot be
relabeled as WBO; non-WBO events cannot claim WBO IDs. Existing WBO validation
and source isolation remain intact.

Four observations have integrated Blade/Ratchet construction. They are stored
without invented ratchets and excluded from conventional combo scoring. Eleven
conventional observations contribute across four editions. The all-integrated
night3-2 edition adds no conventional candidate evidence. HellsScythe Version2.0
is preserved as its existing distinct catalog variant. MT, BS and Nr resolve to
Metal Taper, Bound Spike and Narrow through existing catalog aliases.

Dates are source event dates in Japan, with explicit day precision. The database
requires timestamps, so noon JST is a documented placeholder, not an asserted
start time. Winner placement is1. Final-deck usage is explicit for regular
editions; night-series fixed decks support final usage. First-stage flags are
not inferred. Current series rules establish3on3 but historical brackets, entrant
totals and stadium variants remain unconfirmed. These are winner-only Japanese
series reports, not complete podiums or independent organizer diversity.

All five come from one organizer on three dates. Later rows on the live register
were excluded. The older supplied twelve-article dataset was not imported.
Local totals now include fifty events with eligible stage observations and447
stored observations; conventional usable evidence is narrower.

## Fixed comparison

Training combines the prior frozen23 WBO events with the new eligible conventional
observations, giving27 events represented in conventional scoring. Inventory part
IDs, quantities, candidate rules, k=3 and the fixed factored formula are unchanged.
The same five already-inspected WBO test reports remain held out of scoring.
This is a reused-holdout development comparison, not a new independent test.

| Profile | Current matching combos | Blend matching combos | Both support | Both events hit |
|---|---:|---:|---:|---:|
| Owner | 1/3 | 1/3 | 1 | 1/5 |
| Training top4 | 1/3 | 1/3 | 1 | 1/5 |
| Training top8 | 1/3 | 1/3 | 1 | 1/5 |
| Training top12 | 1/3 | 1/3 | 1 | 1/5 |
| Broad catalog | 1/3 | 1/3 | 1 | 1/5 |

Every selected deck set is unchanged from before this import. Broad current
still exceeds its production candidate cap; its exact objective is computed by
shared search over reported candidates. A legal three-reported-build deck exists,
so omitted unreported candidates cannot improve its coverage-first objective.
Restricted and production outputs match on all four smaller profiles. Blend's
reported-only production search succeeds on all five. No heuristic top-K pruning.

The all-build hindsight support ceilings remain5/4/8/8/8 across these profiles.
Adding this small one-organizer batch filled part of the date gap but produced
no observed ranking improvement. Production scoring formula is unchanged;
eligible evidence available to the application now includes the imported reports.

Private artifacts: `data/local/ai-athlete-normalized.json`,
`data/local/ai-athlete-import-summary.json`,
`data/local/ai-athlete-profile-results.json`. Reproducible local scripts:
`data/local/import_ai_athlete.py` and `data/local/compare_ai_athlete.py`.
