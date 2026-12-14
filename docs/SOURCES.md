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

The [current rulebook URL](https://worldbeyblade.org/rules/x), legacy rule thread, [API documentation](https://leagues.worldbeyblade.org/_docs), and terms pages returned HTTP 403 through the research requests. This did not establish API unavailability: subsequent actual API requests succeeded. No TLS verification was disabled in the project client.

The [August 18 WBO amendment](https://community.worldbeyblade.org/t/x-rules-update-launch-positions-breaks-version-2-0-more/20616) discusses Version 2.0 equivalence, Lightning L-Drago variants, and registered-deck replacement. That is insufficient to establish a complete current legality profile.

The [Curio Cavern event post](https://community.worldbeyblade.org/t/curio-cavern-baltimore-local-saturday-tournament-12-12-26/21570) corroborates no repeated blade, ratchet, or bit, but delegates full rules to a Maryland league document and does not establish first/finals 3on3 stages. It must not be used as complete WBO legality proof or stage eligibility proof.

The draft validator is therefore gated. Turning on a verified profile requires reviewing the full rule source, effective/version date, optional rules, component compatibility, banned parts and duplicate-equivalence cases, then adding representative tests. A Boolean must not be flipped merely to make the demo appear complete.
