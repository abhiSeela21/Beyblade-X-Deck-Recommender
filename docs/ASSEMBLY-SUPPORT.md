# Integrated and CX assembly support

The application uses the reviewed profile
`wbo-x-3on3-assemblies-2026-12-17`; previews use `wbo-x-assembly-draft-1`.
The December 17 browser review of the official [WBO Bey and deck rules](https://worldbeyblade.org/rules/beyblade-x-rules/#bey)
confirmed complete CX/CX Expand assemblies, omitted ratchets for integrated parts,
the basic lock-chip exception, metal-chip uniqueness, and the Gravity/Eclipse ban.
The local catalog supplies `System`, `RatchetIntegrated`, `Combined` and
`LockChipClass` metadata through the [WBO catalog](https://leagues.worldbeyblade.org/api/parts/x).
Antigravity's supporting research remains private in
`data/local/INTEGRATED-CX-RESEARCH.md`.

## Physical builds and ownership

| Build | Owned components required |
| --- | --- |
| Conventional | Blade, ratchet, bit |
| Integrated blade | Complete integrated blade, ordinary bit |
| Combined ratchet/bit | Conventional blade, combined bit |
| CX | Main blade, lock chip, assist blade, ratchet, bit |
| CX Expand | Metal blade, lock chip, over blade, assist blade, ratchet, bit |
| CX/CX Expand with combined bit | Complete modular blade components and combined bit; no separate ratchet |

An integrated blade cannot use another integrated ratchet/bit. CX rejects an
extra over blade; CX Expand requires one. Gravity cannot be paired with Eclipse.
The catalog's complete BulletGriffon unit represents ownership of its complete
upper and lower assembly; the app does not infer ownership of loose subcomponents
or create new Bullet/Rocket combinations.

All deck components are unique by physical identity, except basic lock chips.
Basic chips may repeat only up to the quantity owned. Emperor and Valkyrie may
appear once each, and may coexist. Ratchet-integrated parts consume no invented
ratchet. Alias, Version 2.0 and Lightning L-Drago equivalences remain in effect.

Missing assembly metadata is rejected. Simple ratchets and Simple-only blades
such as ClockMirage are now supported using explicit compatibility flags.
[Simple-ratchet rules and sources](SIMPLE-RATCHETS.md).
Physical authenticity, condition, assembly fit and optional event rules still
require the event judge; this is a base composition check.

## Inventory and API

Inventory CSV accepts Blade, Ratchet, Bit, Lock Chip, Main Blade, Metal Blade,
Over Blade and Assist Blade (camel-case catalog roles are also accepted).
`Blade (built-in ratchet)` and `Bit (combined)` can mark integrated inventory.
Use individual catalog component names; complete names such as DranBrave are not
automatically split into presumed owned components. Verified assembly support
requires a catalog match and the relevant metadata.

Recommendations keep `part_ids` as the list of physical components, now with
two through six entries per build. Mixed-assembly responses also include a
`components` list containing each role, ID and name. `/validate` accepts the same
component lists in any order, rejects duplicated roles and validates complete
assemblies and deck-wide quantities. Saved recommendations preserve this data;
old saved three-part results remain readable.

## Scoring and frozen evaluation

Scoring remains reported-combo count first, then the sum of distinct-event
supports, with stable ties. Exact evidence uses the complete physical component
list; no partial match, made-up ratchet, incidence estimate or performance score
is added. Unreported builds retain their unreported labels. A repeated chip does
not make two different complete assemblies the same combo.

The application explicitly requests extended evidence. `load_evidence()` without
that option remains conventional-only. Frozen `Combo`, rules, optimizer,
evaluation code and training snapshot are unchanged. The old verified and draft
profile IDs retain their conventional behavior. Do not substitute this new
application profile into the pre-registered frozen comparison.

Conventional-only inventories retain the capacity path. Mixed inventories use
the same exact bounded search with physical identity and quantity constraints.
The full space is capped at 250,000 candidates and 200,000 search work units. If
the candidate ceiling is exceeded, all owned, valid reported builds can still
certify the entire requested result set when enough fully reported legal decks
exist and normalized names have unambiguous ordering. In that case the response
labels the certificate and says the full count exceeds the ceiling; it does not
pretend to have counted the whole space. Failures return no partial decks.

Tests cover mixed evidence loading, 2/3/5/6-part layouts, shared-chip quantity
accounting, metal-chip rules, missing/extra components, the compatibility ban,
exhaustive ordering comparisons, candidate-limit certificates, API persistence,
and Chromium import/reload/results/citations against isolated synthetic fixtures.

Validation: 227 project checks plus the 201 untracked local oracle checks passed
(428 total), with PostgreSQL and Chromium enabled, no skips and two dependency
deprecation warnings. Ruff lint/format and JavaScript syntax passed. A separate
live acceptance check using the owner's original December inventory returned
three decks containing an integrated build; all owned-quantity and composition
checks passed without fabricated ratchets. Its private report is under
`data/local/owner-assembly-check-*.json`. No frozen holdout evaluation was run.
