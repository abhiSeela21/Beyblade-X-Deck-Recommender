# Simple-ratchet support

The application supports catalog-confirmed Simple ratchets and Simple-only blades,
including ClockMirage / Mirage Clock, under the existing application assembly
profile. Scoring remains exact reported-combo coverage, then distinct-event
support, with stable ties. No recommendation-quality experiment was run.

## Compatibility and sources

Takara Tomy's [ClockMirage customization notice](https://beyblade.takaratomy.co.jp/beyblade-x/help/ratchet/)
and [UX-16 product page](https://beyblade.takaratomy.co.jp/beyblade-x/lineup/ux16.html)
limit the blade to Simple-type ratchets. Its [manual](https://beyblade.takaratomy.co.jp/beyblade-x/manual/UX-16_manual.pdf)
describes the same restriction. The notice served a maintenance page during the
December 17 review; the indexed official notice, product page and manual supplied
the restriction. Antigravity's local research independently agreed.

Simple construction does not make a ratchet exclusive to ClockMirage. Official
[UX-10](https://beyblade.takaratomy.co.jp/beyblade-x/manual/UX-10_manual.pdf) and
[CX-02](https://beyblade.takaratomy.co.jp/beyblade-x/manual/CX-02_manual.pdf) manuals
show Simple ratchets used with other blades. The [WBO catalog](https://leagues.worldbeyblade.org/api/parts/x)
records `Simple` on ratchets and `SimpleRatchetsOnly` on blades.

| Blade / build | Simple ratchet | Standard ratchet | Combined ratchet/bit |
| --- | --- | --- | --- |
| Simple-only blade | Required, with an ordinary bit | Rejected | Rejected |
| Ordinary blade | Allowed | Allowed | Allowed without separate ratchet |
| Complete CX / CX Expand blade | Allowed | Allowed | Allowed without separate ratchet |
| Ratchet-integrated blade | Rejected | Rejected | Rejected; use an ordinary bit |

The reviewed catalog identifies 3-85, 4-55, 7-55, 9-65 and M-85 as Simple ratchets,
and ClockMirage as Simple-only. These names are descriptive examples, not a hardcoded
allowlist. The app uses explicit metadata; height codes and editorial inventory
notes never establish compatibility. Missing classification cannot satisfy a
Simple-only blade. Current combined bits Operate and Turbo cannot substitute for
a classified standalone Simple ratchet.

## Inventory, evidence and frozen behavior

Import Simple ratchets using ordinary `Ratchet` CSV rows and catalog names.
ClockMirage can be imported as `Blade`, including the catalog alias `Mirage Clock`.
No new inventory quantity model or database migration is needed. The UI labels
Simple ratchets and blades requiring them and retains their quantities after reload.

These builds still have three physical IDs: blade, ratchet and ordinary bit.
Exact matching and event deduplication are unchanged. Deck validation requires
ownership and forbids repeated ratchet identities even if multiple copies are owned.

`application_parts` projects `simple` / `simple_only` configurations from source
flags while preserving stored metadata and the legacy `unknown` classifications.
The frozen mapping, models, rules, optimizer, training and profile IDs are unchanged;
the legacy rule profile still excludes these parts. No source imports or frozen
inventory changes were made for this feature.

Validation passed 238 project checks plus 201 local untracked oracle checks
(439 total), with PostgreSQL and Chromium enabled, no skips and two dependency
warnings. Ruff lint/format and JavaScript syntax passed. Tests cover all five
catalog Simple names, non-name-based classification, ordinary/CX/CX Expand usage,
incompatible standard/combined choices, missing ownership, legacy exclusion,
exact reported evidence, saved results and the browser import/reload/results flow.
The owner's full inventory also passed a separate live three-deck ownership and
composition check; that is an acceptance check, not evidence of improved predictions.

Research remains local in `data/local/SIMPLE-RATCHET-RESEARCH.md`. Future combined
bits with a Simple-compatible interface or new manufacturer-specific exceptions
need explicit metadata and compatibility review before support is claimed.
