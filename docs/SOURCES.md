# Source verification

## Live API checks

On December 13, 2026, the project virtual environment successfully fetched:

- `GET https://leagues.worldbeyblade.org/api/parts/x`
- `GET https://leagues.worldbeyblade.org/api/tournament/list?page=1&per_page=5`
- `GET https://leagues.worldbeyblade.org/api/tournament/winning-combos/{WBOEventID}` for a returned event

The catalog contained 139 blades, 38 ratchets, 55 bits, 30 lock chips, eight over blades, and 19 assist blades. Stadium and optional-rule arrays were also present. All six recognized physical part categories map through typed source IDs; extra metadata remains in private source captures. The API's `Version` and lifecycle fields are retained without assuming they establish hardware equivalence or legality.

The observed list envelope and basic winning-combo fields matched the supplied guide. Local tournament IDs and WBO event IDs are distinct. The observed list row did not contain stage battle configurations. Nullable modular slots and independent first/finals flags were present in combo reports. A small capture imported five tournament records and nine observations; replay created zero additional catalog source keys, tournaments, or observations. Coverage remains partial.

These checks establish those observed payloads, not every nullable case, pagination limit, date-filter semantic, aggregate percentage scale, 404 meaning, or upstream rate limit. The client intentionally limits request size/retries and retains unknown fields. A long `Retry-After` stops the job rather than retrying before the requested delay. No fan-out scheduler is enabled.

Source captures remain in ignored local storage. The [official API announcement](https://community.worldbeyblade.org/t/wbo-leagues-an-updated-leaderboard-experience/20751) confirms public API access, but explicit redistribution terms remain unverified. Do not publish captured datasets as repository fixtures until permitted reuse is established.

## Rules verification

The [current rulebook URL](https://worldbeyblade.org/rules/x), legacy rule thread, [API documentation](https://leagues.worldbeyblade.org/_docs), and terms pages returned HTTP 403 through the research requests. This did not establish API unavailability: subsequent actual API requests succeeded. No TLS verification was disabled in the project client.

The [August 18 WBO amendment](https://community.worldbeyblade.org/t/x-rules-update-launch-positions-breaks-version-2-0-more/20616) discusses Version 2.0 equivalence, Lightning L-Drago variants, and registered-deck replacement. That is insufficient to establish a complete current legality profile.

The [Curio Cavern event post](https://community.worldbeyblade.org/t/curio-cavern-baltimore-local-saturday-tournament-12-12-26/21570) corroborates no repeated blade, ratchet, or bit, but delegates full rules to a Maryland league document and does not establish first/finals 3on3 stages. It must not be used as complete WBO legality proof or stage eligibility proof.

The draft validator is therefore gated. Turning on a verified profile requires reviewing the full rule source, effective/version date, optional rules, component compatibility, banned parts and duplicate-equivalence cases, then adding representative tests. A Boolean must not be flipped merely to make the demo appear complete.
