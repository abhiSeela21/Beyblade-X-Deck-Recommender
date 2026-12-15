# Source verification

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
