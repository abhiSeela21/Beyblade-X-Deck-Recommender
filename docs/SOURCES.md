# Source verification

## Non-WBO organizer reports — December 16, 2026

Five Ai no Athlete Cup editions were normalized from the organizer's register,
using a separate source namespace, date-only Japanese event dates, winner-only
placement and documented series-rule limitations. Fifteen observations imported;
four integrated builds remain outside conventional scoring. No physical catalog
parts or metadata changed; replay added zero records. [Source links,
normalization and comparison](NON-WBO-IMPORT-COMPARISON.md).

## Fixed blend test reports — December 16, 2026

Five previously uncaptured December 13–15 UTC reports were verified in the browser
before combo capture: [InBEYsion](https://worldbeyblade.org/tournaments/inbeysion-weekly-december-14th/),
[Brayan's Domain](https://worldbeyblade.org/tournaments/brayans-domain-2/),
[EXL](https://worldbeyblade.org/tournaments/exl-i-solstice-week-7/),
[Liga BBX S2](https://worldbeyblade.org/tournaments/ranked-s2-expand-13-12-2026/),
and [Portland 47](https://worldbeyblade.org/tournaments/portland-trail-bladers-tournament-47/).
Canonical primary organizer handles match public profile IDs 363377, 389787,
404821, 410552 and 372236 respectively. Both stage controls explicitly identify
3on3. Forty-five observations imported; replay added zero. Local totals: 45
eligible events, 432 stored observations; organizer mapping 37 events/32 accounts.
[Protocol, exposure caveats, optional rules and results](FACTORED-FRESH-HOLDOUT.md).

## Placement audit and additional test reports — December 16, 2026

The [official winning-combo form](https://wc.worldbeyblade.org/) associates stage-use checkboxes with combos under placed players. [WBO's January2026 reporting clarification](https://community.worldbeyblade.org/t/the-future-of-wbo-ranked-seasons-masters-more/18517) establishes that a reported combo can have lost; participation in a battle is sufficient. Field mapping is inferred from the source interface, not a formally verified API schema. Treat placement as eventual finisher association, not a combo win rate or stage-specific finish.

Four previously uncaptured reports were browser-verified using explicit first/final3on3 controls: [Deck the Halls,130326](https://worldbeyblade.org/tournaments/3on3-deck-the-halls-bey-bash/), [Top Cut Toy Drive,130279](https://worldbeyblade.org/tournaments/top-cut-toy-drive/), [Shark Adventures11,130563](https://worldbeyblade.org/tournaments/shark-adventures-11/), and [Semmes,130359](https://worldbeyblade.org/tournaments/beyblade-semmes-12-13-26/). First-post snapshots already reviewed during earlier format research establish accounts8397,100489,377926,405584 respectively; browser organizer names match BlazeWheeler,LiteralGrill,Lost_L4,strwpup. API titles and canonical URLs matched reviewed identities. Halls' failed initial tab click exposed its default Results panel incidentally; candidacy and scorer settings were fixed beforehand and all selections were retained.

Thirty-seven observations were imported across four eligible events; three event records were new and one was previously pending. Replay created zero records. Dataset totals are40 events with verified eligible evidence and387 stored observations. Numeric organizer coverage is32 events across28 accounts; six recent-training accounts, PSA and Sweaty15 remain unmapped. [Audit, fixed scorer, comparison results and limitations](PLACEMENT-EXPERIMENT.md).

## Recent training expansion — December 16, 2026

Browser stage controls and Event Info verified six December 5–6 events before their combo capture. Selection used dates and listed organizer identities; no previous-year material was added.

| WBO event ID | Primary canonical source | Listed organizer | Eligible stage coverage |
| --- | --- | --- | --- |
| 130414 | [Buzz Bowl 21](https://worldbeyblade.org/tournaments/buzz-bowl-21/) | Temak | Both 3on3 |
| 129856 | [Impulse Awaken Saga](https://worldbeyblade.org/tournaments/impulse-events-awaken-saga/) | Latte | 3on3 first only; Counter finals excluded |
| 130613 | [Out-the-Top Week 0](https://worldbeyblade.org/tournaments/out-the-top-%e2%9c%a6-week-0/) | RAW | Both 3on3 |
| 130020 | [Dark Phoenix Cup](https://worldbeyblade.org/tournaments/dark-phoenix-cup-banana-games-x-wbo/) | Dan | Both 3on3 |
| 130418 | [Off-Grounds Showdown 1](https://worldbeyblade.org/tournaments/off-grounds-showdown-1/) | UVA_Beyblade | Both 3on3 |
| 130235 | [Looty's Lair Christmas Miracle](https://worldbeyblade.org/tournaments/a-christmas-miracle-lootys-lair-erie-2026/) | Chris0621 | Both 3on3 |

Exact API titles and source URLs matched the review registry. Sixty-three observations were imported; Impulse's seven finals-only Counter observations are stored but excluded from scoring. Eleven first-stage observations remain eligible there. Replay added zero records; no catalog parts were created. Numeric account IDs for these six listed organizers remain unknown and are not inserted into the account map. Coverage now comprises thirty-six events with verified eligible evidence and 350 stored observations; confirmed numeric account mapping remains twenty-eight events across twenty-four accounts. Captures and research remain private. [Freshness bounds, fixed-profile comparison, and limitations](RECENT-TRAINING.md).

## Browser-verified additional reports — December 16, 2026

The in-app browser loaded the two previously blocked canonical pages after automatic security verification. No CAPTCHA interaction was required. Stage controls and Event Info established both stages before API capture.

| WBO event ID | UTC date | Canonical primary source | Listed organizer | First / final stage |
| --- | --- | --- | --- | --- |
| 135036 | December 15 | [PSA Weekly 12/15](https://worldbeyblade.org/tournaments/psa-weekly-12-15-ranked/) | ikale, co-organizer Fishscvle | 3on3 four-point Swiss / four-point best-of-three single elimination |
| 135089 | December 15 | [Sundown Showdown #7](https://worldbeyblade.org/tournaments/sundown-showdown-7/) | MF-BOOM; body credits Kaboom!!! and Bleck3v3 | 3on3 five-point Swiss / four-point best-of-three single elimination |

Both IDs were absent from prior combo captures and the stage registry. PSA is a new listed organizer, while Sundown's series/account is already in training. Its existing MF-BOOM mapping is retained; PSA's numeric account ID remains unknown. Organizer coverage is twenty-eight of thirty events across twenty-four confirmed numeric accounts. PSA and Sweaty Sundays #15 are unmapped.

PSA's default Results panel incidentally displayed podium combos on initial navigation. No candidates were filtered on those results and scoring settings were fixed earlier, but this limits claims of blinded selection. Sundown was inspected on Event Info. Browser review notes are private. Imported eighteen observations and two events; replay added zero records. Eligible totals are thirty events and 287 observations. [Coverage results and limitations](DIVERSE-ALTERNATIVES.md#browser-recovery-and-second-batch-results).

## Diverse-alternatives test sources — December 16, 2026

Three new reports were selected using exact API identities, UTC dates, and first organizer posts before outcome capture. Selected event IDs were absent from previous capture manifests and stage registries. All three authors are new distinct reviewed accounts.

| WBO event ID | API UTC date | Organizer source | Account ID | First stage / finals |
| --- | --- | --- | --- | --- |
| 129391 | December 12 | [Iowa December Duelfest](https://community.worldbeyblade.org/t/21184) | 378813 | Explicit 3on3, four points / four points best of three |
| 130390 | December 12 | [Friday Night #107L](https://community.worldbeyblade.org/t/21632) | 353612 | Explicit 3on3, Swiss four points / top cut seven points |
| 129897 | December 13 | [RMBA X-Treme #22](https://community.worldbeyblade.org/t/21411) | 348677 | Explicit 3on3, five points / seven points |

Bracket structures are left unspecified where the source does not establish them. Exact API titles and event URLs matched the reviewed registry. Thirty observations were added, without new catalog parts; replay created zero records. Eligible totals are twenty-eight events and 269 observations. Organizer mapping covers twenty-seven events and twenty-four distinct accounts; Sweaty Sundays #15 remains unknown.

New PSA and Sundown entries lacked located matching announcements. Mischief and Candy title searches did not locate exact events. Prior exclusions and already captured reports were omitted before selection. No outcome topics were opened during format verification. Primary snapshots and captures remain private. [Fixed method and results](DIVERSE-ALTERNATIVES.md)

## Additional fresh organizers — December 15, 2026

Two more events were selected before combo capture, with new announcement accounts distinct from each other and the existing reviewed mapping.

| WBO event ID | UTC date | Primary organizer announcement | Author ID | Verified format |
| --- | --- | --- | --- | --- |
| 130433 | December 12 | [Neophoenix’s Dragoons Domain](https://community.worldbeyblade.org/t/neophoenixs-dragoons-domain/21653) | 363559 | Tournament-wide 3v3 deck matches, Swiss five points, single elimination finals seven points |
| 130524 | December 13 | [Spin for Initiative #3](https://community.worldbeyblade.org/t/spin-for-initiative-blades-bits-swords-spoons-3/21692) | 367556 | Both stages best-of-three four-point sets under the linked guide's 3on3 format; bracket structures unspecified |

Spin's announcement links the [MD BBX Regulations Guide](https://docs.google.com/document/d/15BCqB2hsdQN6FamqagtLYQGGqnE_GGq5KH5-5WzgxOc/edit), reviewed via its public text export. The guide explicitly defines a three-Bey 3on3 deck, ordered sequential use, cycling after the third Bey, and best-of-three four-point sets. This additional primary evidence resolves its earlier exclusion. The registry records the combined announcement and linked-guide basis. Neophoenix's global 3v3 deck wording is interpreted as 3on3 consistently with prior verified entries.

PTL VOL14 was excluded because both stages explicitly use Counter Battle. Curio and SuperStar require three Beys but do not establish 3on3; their linked guide export returned HTTP 410. Shark and Semmes lack sufficient format details. Exact announcements were not located for Nook56, Liga BBX Expand13/12 and Beaches6. Previously captured Liga Vale outcomes were excluded from fresh selection. No outcome reports were opened during this selection.

Imports added 23 observations and one event record; the second event record was already pending and previously excluded. Replay created zero records. Local eligible coverage is now 25 events and 239 observations. Reviewed organizer metadata covers 24 events and 21 accounts. Source snapshots and captures remain private. [Separate and cumulative results](FRESH-HOLDOUT.md#second-batch-results).

## Fresh-report holdout — December 15, 2026

Three events were selected using dates and organizer stage descriptions before fetching their winning-combo reports. All were absent from the original twenty-event cohort. Their announcement authors are distinct and absent from the earlier reviewed account mapping.

| WBO event ID | UTC date | Organizer announcement | Author ID | First stage | Finals |
| --- | --- | --- | --- | --- | --- |
| 130608 | December 14 | [One Up TCG #3](https://community.worldbeyblade.org/t/beyblade-x-one-up-tcg-3/21733) | 400564 | 3on3, four points, Swiss | 3on3, four points, single elimination |
| 130551 | December 12 | [Droolers Unlimited #1](https://community.worldbeyblade.org/t/droolers-unlimited-1-brooklyn-game-knight-dec-12-12/21698) | 400347 | 3on3, five points, Swiss | 3on3, seven points, single elimination |
| 130415 | December 12 | [Battle of the Sage’s #13](https://community.worldbeyblade.org/t/battle-of-the-sages-13/21645) | 322778 | 3on3, five points, group round robin | 3on3, seven points, single elimination |

The first two announcements explicitly name both stages' 3on3 formats. Sage's tournament-wide 3on3 statement applies to its explicitly described first and final stages. Exact API titles and canonical event URLs matched the registry. Each report added nine observations, and replay added zero records. The local cohort now contains 23 eligible events and 216 observations. Reviewed organizer accounts cover 22 events and nineteen distinct accounts; Sweaty Sundays #15 remains unknown.

InBEYsion Weekly December 14th and Portland #47 lacked a located matching announcement. Deck the Halls lacked stage definitions. Spin for Initiative referenced external rules and a deck case without establishing both stages' deck format. Top Cut Toy Drive lacked explicit deck size. EXL Solstice lacked explicit first-stage format. A Semmes search received HTTP 429. These candidates were excluded before outcome capture. No winning-combinations topic was opened during selection.

The fixed seventeen-event training cohort excludes the original three December 12–13 test reports. The new reports are held out together and individually, with unchanged scoring settings. [Protocol and results](FRESH-HOLDOUT.md). Raw reports, announcement snapshots, and private inventory remain excluded from Git.

## Live API checks

On December 13, 2026, the project virtual environment successfully fetched:

- `GET https://leagues.worldbeyblade.org/api/parts/x`
- `GET https://leagues.worldbeyblade.org/api/tournament/list?page=1&per_page=5`
- `GET https://leagues.worldbeyblade.org/api/tournament/winning-combos/{WBOEventID}` for a returned event

The catalog contained 139 blades, 38 ratchets, 55 bits, 30 lock chips, eight over blades, and 19 assist blades. Stadium and optional-rule arrays were also present. All six recognized physical part categories map through typed source IDs; extra metadata remains in private source captures. The API's `Version` and lifecycle fields are retained without assuming they establish hardware equivalence or legality.

The observed list envelope and basic winning-combo fields matched the supplied guide. Local tournament IDs and WBO event IDs are distinct. The observed list row did not contain stage battle configurations. Nullable modular slots and independent first/finals flags were present in combo reports. A small capture imported five tournament records and nine observations; replay created zero additional catalog source keys, tournaments, or observations. Coverage remains partial.

These checks establish those observed payloads, not every nullable case, pagination limit, date-filter semantic, aggregate percentage scale, 404 meaning, or upstream rate limit. The client intentionally limits request size/retries and retains unknown fields. A long `Retry-After` stops the job rather than retrying before the requested delay. No fan-out scheduler is enabled.

The API documentation subsequently loaded in an ordinary browser after its automatic security check. It documents title search (`search`, maximum 100 characters), numeric `format` filtering, and a server page-size maximum of 100. The client keeps its own smaller limit of 50. Title/format filtering was exercised with live requests. Date-filter semantics and upstream rate limits still require separate verification.

Source captures remain in ignored local storage. The [official API announcement](https://community.worldbeyblade.org/t/wbo-leagues-an-updated-leaderboard-experience/20751) confirms public API access, but explicit redistribution terms remain unverified. Do not publish captured datasets as repository fixtures until permitted reuse is established.

## Verified 3on3 evidence update — December 14, 2026

On December 13, the live WBO organizer pages explicitly displayed 3on3 for both stages of these events:

| WBO event ID | Event | First stage | Final stage |
| --- | --- | --- | --- |
| 134983 | [Sweaty Sundays #15](https://worldbeyblade.org/tournaments/beyblade-x-sweaty-sundays-901-games-15/) | 3on3, four points, Swiss | 3on3, seven points, single elimination |
| 130606 | [Sweaty Sundays #14](https://worldbeyblade.org/tournaments/beyblade-x-sweaty-sundays-901-games-14/) | 3on3, four points, Swiss | 3on3, seven points, single elimination |
| 130323 | [Vortex Locals #8](https://worldbeyblade.org/tournaments/vortex-locals-8-12-06-26/) | 3on3, four points, Swiss | 3on3, four points, single elimination |
| 129635 | [Beyblade Dojo Series#10](https://worldbeyblade.org/tournaments/beyblade-dojo-series10/) | 3on3, five points, Swiss | 3on3, seven points, single elimination |
| 130582 | [Boba & Beys TRIFECTA #1](https://worldbeyblade.org/tournaments/boba-beys-trifecta-1/) | 3on3, four points, best of three, Swiss | 3on3, four points, best of three, single elimination |

The review evidence is recorded in `data/verified_stages.json`. Event titles and canonical URLs must match the API record before the import uses that evidence. On December 14, all five real reports were present in the local database: 45 observations across five eligible events. Four other known event records remain pending and do not contribute evidence. Replaying the four additional captures created zero extra source parts, events, or observations.

The private-inventory calculation and browser results both produced lineups with three reported combos and nonzero event support. No editorial inventory labels or synthetic fixtures were used for those results. These are reporting-support rankings from a small selected cohort, not win rates or validated predictions. Optional rules and scoring lengths differ across these events; the shared evidence criterion is the source-confirmed 3on3 battle configuration.

## Rules verification

The canonical rulebook opened through WBO's Resources navigation in an ordinary browser on December 14, 2026. The review covered Bey and deck construction, part equivalences, equipment and bans, the 3on3 battle type, and the optional rules. WBO's August 18, 2026 amendment confirms the current Version 2.0 and Lightning L-Drago rules. [WBO rulebook](https://worldbeyblade.org/rules/beyblade-x-rules/) · [August 2026 amendment](https://community.worldbeyblade.org/t/x-rules-update-launch-positions-breaks-version-2-0-more/20616)

The review supports the project's base composition profile for conventional parts with matches in a locally imported WBO catalog. The project records the review date because the rulebook does not display a publisher version. Generic sample data alone supports draft previews. The profile documents the physical and event-level checks that remain with tournament organizers. [WBO deck composition profile](WBO-RULES.md)

## Verified 3on3 evidence update — December 15, 2026

Two more reports were captured by title. The live API returned the expected WBO event ID, title, and canonical URL for each report. Both organizer announcements describe the stage formats.

| WBO event ID | Organizer announcement | First stage | Final stage |
| --- | --- | --- | --- |
| 130209 | [Kryptonic Comics Episode III](https://community.worldbeyblade.org/t/beyblade-x-kryptonic-comics-episode-iii-happy-holidays/21555) | 3on3, four points, best of three, Swiss | 3on3, four points, best of three, single elimination |
| 130419 | [Xtreme Dashwood #8](https://community.worldbeyblade.org/t/xtreme-dashwood-8/21649) | 3on3, four points, Swiss | 3on3, four points, best of three, single elimination |

Each report added nine eligible observations. Both replays added zero source parts, events, or observations. The local demo now has 63 observations from seven available, eligible events spanning December 6–13, 2026. Four other event records remain pending. Both additions appear in the ranking evidence with their organizer source links. The cohort still reflects selected events and a short reporting window.

## Expanded evaluation cohort — December 15, 2026

The next batch selected older completed events from the previously captured tournament list by organizer stage information and matching source identity. Combo outcomes were inspected after selection. Four reports were imported, adding 40 observations and extending the cohort to December 5–13 UTC.

| WBO event ID | Organizer announcement | First stage | Final stage | Observations |
| --- | --- | --- | --- | --- |
| 129572 | [Bethel Beyblade Battles #2](https://community.worldbeyblade.org/t/bethel-beyblade-battles-2/21267) | 3on3, four points, Swiss | 3on3, seven points, single elimination | 12 |
| 130204 | [Robust X PoCo Breakpoint #03](https://community.worldbeyblade.org/t/robust-x-poco-breakpoint-03/21550) | 3on3, five points, Swiss | 3on3, seven points, single elimination | 9 |
| 130277 | [Battle at the VFW #4](https://community.worldbeyblade.org/t/battle-at-the-vfw-4/21580) | Deck of three unique-part Beys, four points, best of three, Swiss | Same deck format, four points, best of three, single elimination | 10 |
| 130376 | [Crimson Dawn](https://community.worldbeyblade.org/t/crimson-dawn/21623) | 3V3 deck battle, five points, Swiss | Same deck format, seven points, finals | 9 |

VFW's deck of three unique-part Beys and Crimson Dawn's 3V3 deck battle are interpreted as 3on3 in the registry. Their verification methods record that interpretation. Crimson Dawn's announcement leaves the finals bracket structure unspecified. PoCo took place December 5 locally and December 6 UTC.

All four imports replayed with zero extra source parts, events, or observations. The local demo now contains eleven eligible events and 103 observations. Four previously pending event records remain excluded from ranking. The cohort remains selected and covers nine calendar days. Captures and announcement snapshots are stored privately under ignored local storage.

Rippers Riot II on November 29 was initially excluded from this batch because its API record supplies a legacy relative `MyBBLink`. All twelve November rows in the supplied list snapshot used legacy relative links. The subsequent legacy-link update below resolves this import limitation.

## Legacy event links and November evidence — December 15, 2026

The importer now resolves recognized `Thread-…--eventID` paths against `https://worldbeyblade.org/` and checks the embedded event ID against `WBOEventID`. The source title and normalized absolute event URL must match the reviewed registry. The original link stays in raw event metadata. Normalization operates locally on existing captures.

Rippers Riot II, WBO event 130208, occurred November 29 UTC. Its organizer announcement specifies a global three-versus-three deck format, first-to-four Swiss, and first-to-four best-of-three single-elimination top cut. The registry records that wording as the basis for its 3on3 interpretation. The announcement was refreshed and reviewed before import. [Organizer announcement](https://community.worldbeyblade.org/t/rippers-riot-ii/21554)

Replaying the existing capture added one event and nine observations. A second replay added zero source parts, events, or observations. The local cohort now has twelve eligible events and 112 observations spanning November 29–December 13 UTC, with four other event records pending. Earlier November rows require their own stage review before eligibility can be assigned.

## Older November cohort — December 15, 2026

Four more events were selected by date and explicit organizer stage evidence before fetching their combo reports. Each captured API title and normalized legacy event URL matched its reviewed registry entry.

| WBO event ID | Date UTC | Organizer announcement | First stage | Final stage | Observations |
| --- | --- | --- | --- | --- | --- |
| 130313 | November 22 | [Sweaty Sundays #12](https://community.worldbeyblade.org/t/beyblade-x-sweaty-sundays-901-games-12/21595) | 3on3, four points, Swiss | 3on3, seven points, single elimination | 12 |
| 130352 | November 24 | [Portland Trail-Bladers #44](https://community.worldbeyblade.org/t/portland-trail-bladers-tournament-44/21614) | 3v3, five points, Swiss | 3v3, seven points, single elimination | 8 |
| 130434 | November 29 | [Sweaty Sundays #13](https://community.worldbeyblade.org/t/beyblade-x-sweaty-sundays-901-games-13/21654) | 3on3, four points, Swiss | 3on3, seven points, single elimination | 11 |
| 130394 | November 29 | [Portland Trail-Bladers #45](https://community.worldbeyblade.org/t/portland-trail-bladers-tournament-45/21636) | 3v3, five points, Swiss | 3v3, seven points, single elimination | 9 |

The Portland announcements specify a global 3v3 format with no repeating parts and describe both stages under it. The registry records its interpretation as 3on3. Both Sweaty Sundays announcements explicitly identify 3on3 battle rules for each stage.

Each import replayed with zero extra source parts, events, or observations. The local database now has sixteen eligible events and 152 observations spanning November 22–December 13 UTC. Four pending event records remain excluded from scoring. These additions extend the chronology through recurring event series, so organizer concentration remains a limitation.

Shark Adventures #10 was excluded before combo capture because the reviewed organizer body gives point targets and repeat-part restrictions without explicitly identifying deck size. LLT Open Locals and Sundown Showdown #4 were found but left for a later batch after four events were verified. One Grid Zone title search returned HTTP 429 and was left unverified. Local research and raw captures remain ignored.

## Different-organizer November batch — December 15, 2026

Four events from new series were selected before retrieving their combo reports. Their public announcement authors are distinct from each other and from the twelve confirmed author accounts in the existing cohort. The existing-cohort author audit covered fifteen of sixteen events. Sweaty Sundays #15's announcement account remains unconfirmed. After the additions, nineteen of twenty events have confirmed announcement authors, with sixteen distinct accounts. Announcement accounts provide a check on organizer diversity alongside the event-series names.

| WBO event ID | Date UTC | Organizer announcement | Announcement author | First stage | Final stage | Observations |
| --- | --- | --- | --- | --- | --- | --- |
| 130056 | November 24 | [Sundown Showdown #4](https://community.worldbeyblade.org/t/sundown-showdown-4/21479) | MF-BOOM, announcement credits Kaboom!!! | 3on3, five points | 3on3, four points, best of three | 10 |
| 130328 | November 28 | [LLT Open Locals 3v3](https://community.worldbeyblade.org/t/llt-open-locals-3v3/21605) | Slinkdizzle34 | 3on3, five points, Swiss | 3on3, four points, best of three, single elimination | 9 |
| 130288 | November 28 | [Battle City Clash at BCG #2](https://community.worldbeyblade.org/t/battle-city-clash-bcg-2/21590) | Khaeotic | 3on3, five points, Swiss | 3on3, five points, best of three | 9 |
| 130552 | December 4 | [Dran's Den #5](https://community.worldbeyblade.org/t/drans-den-5/21699) | VildeScarz | 3v3, seven points, Swiss | 3v3, seven points, double elimination, grand finals best of three | 9 |

LLT's locked deck of three unique combos applies across its stages. The registry interprets Dran's tournament-wide 3v3 wording as 3on3. Sundown's announcement leaves bracket structures unspecified. Battle City's verification covers the main first and final stages described in its announcement.

The four captures matched reviewed titles and URLs and replayed with zero additional source parts, events, or observations. The local cohort now has twenty eligible events and 189 observations spanning November 22–December 13 UTC. Four other event records remain pending. Sweaty Sundays remains the largest series at four events, now 20% of the cohort compared with 25% before this batch. Sweaty Sundays and Portland combined account for six events, falling from 37.5% to 30%.

Glorious Victory, Grid Zone, Okanagan Monthly #3, and Across the River #3 were left unverified because the reviewed bodies did not explicitly establish the required battle format and stages. Nook Arena's search result identified a casual format. Vanguard's search produced a winning-combinations topic, which was left unread during selection. Detailed author evidence, exclusions, and captures remain in ignored local research storage.
