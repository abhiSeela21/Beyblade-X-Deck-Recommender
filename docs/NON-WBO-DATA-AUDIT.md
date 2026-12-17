# Supplied non-WBO results: suitability audit

Located at `data/non_wbo_tournament_results.json`, not `data/local/`. The supplied
file is preserved unchanged. Audit performed December 16, 2026; no database import
or recommendation changes.

## Contents

- 12 article records, labeled dates October 2024–October 2026.
- 169 player/division entries and 488 combo entries, before deduplication.
- 150 match records with 563 battle rows, including score and finish descriptions.
- No records labeled November 12–December 11, 2026; none fills December 7–11.
- All records cite the same reporting website, okuyama3093.com. Multiple countries
  or competitions do not establish multiple independent organizer sources.

This is useful historical evidence and a potential source of battle-level
outcomes, unlike podium-only usage data. It is insufficient for the immediate
recent-training gap. Historical format-specific experiments could use it after
normalization, with distinct dated training/test cohorts.

## Source spot checks

[Tokyo GP2026 report](https://okuyama3093.com/beybladex-gp2026tokyo-result/)
was published October 12, but explicitly dates the final tournament October 11.
Its tables contain pairings, builds, score progressions and finish methods. The
JSON uses October 12 as `date`, so that field is not reliably the event date.

[2024 G1 summary](https://okuyama3093.com/beyblade-xtremecup2024-g1result/)
covers Sendai, Fukuoka, Osaka and Tokyo qualifiers, rather than one tournament.
The page dates Sendai June 1 and Osaka July 15; the JSON groups players under one
`Main` division and a single October 9 date. Treating that record as one event
would misdate evidence and merge distinct first-place finishers. Each qualifier
needs its own source-backed identity/date, preserving division and match context.

These are third-party reports about official events, not official results simply
because the organization field says Takara Tomy. Other articles have not all been
individually verified; the spot checks establish why bulk import is premature.

## Structural checks

38 of 169 player/division entries have a combo count other than three. These may
be incomplete observations or usage unions across matches; they are not safely
interpreted as a simultaneous legal deck. Even exactly three observed builds do
not independently establish a registered deck.

Four combo entries lack a conventional component: one Wizard Rod 3-60 record
has an unknown bit, while three Glory Valkyrie entries omit a ratchet and require
integrated configuration handling. The latter are not ordinary missing values.
Another 21 combo entries include modular fields such as lock chip/assist blade.
Current conventional-only ranking cannot silently flatten those configurations.

All 563 battle rows have scores, but 21 lack at least one parsed `p1_parts` or
`p2_parts` object. These need source review or exclusion. Score progressions may
allow winner inference, but draws, corrections, match resets and changing finish
point values must be checked before computing battle win rates. These selected
late-stage matches are not representative of every entrant or matchup.

## Recommended use

Keep the raw file as supplied. Normalize article, tournament, division, match,
battle and player-within-event as separate identities; verify event dates and
rules; resolve parts by configuration; retain unknown values explicitly. Track
source URLs down to the original organizer or official footage where available.
Use the historical data for a separate historical/model-development cohort.

For current recommendations, prioritize source-verified November/December2026
results, especially December7–11. A research subagent was dispatched for organizer
results including non-WBO sources; findings are private under
`data/local/non-wbo-recent-research.md`. No new scoring formula or stale evidence
was added to production based on this audit.

The search found five winning-deck reports in the [Ai no Athlete Cup organizer
register](https://bblovea.netlify.app/record/): two November29 editions, December5,
and two December8 night editions. The last two fill the priority date gap. They
span one organizer and three dates, are winner-only, and include integrated builds
requiring configuration-aware normalization. Current [night-series
rules](https://bblovea.netlify.app/night/) establish fixed-deck3on3 with varying
bracket/stadium details; applicability of every current rule to each historical
edition remains unconfirmed. Exact original strings and explicit date labels are
preserved in the private research note. No import was performed.

Mixed-date source pages exposed later result rows during discovery. Those rows
were not retained as proposed test data; future blind evaluations should use
independent sources not surfaced in this research.
