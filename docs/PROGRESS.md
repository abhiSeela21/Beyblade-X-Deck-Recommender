# Evidence-ranking checkpoint — December 14, 2026

The evidence-ranking and base WBO 3on3 deck composition milestones are complete. The verified profile is documented in [WBO-RULES.md](WBO-RULES.md).

Completed:

- All five organizer-verified 3on3 events are imported. The local database has 45 observations across five eligible events; four other known event records remain pending and excluded.
- Each of the four additional captures was replayed successfully with zero extra parts, events, or observations.
- The owner's actual inventory generates lineups with three reported combos and nonzero event support. Detailed inventory and recommendation output remain private under ignored local storage.
- The app is running at `http://127.0.0.1:8000`. The browser shows evidence-ranked results, per-combo counts, expandable event citations, and stage-verification labels/links.
- The lineup builder and direct validator share the verified profile for conventional WBO catalog parts. The app shows the profile ID, rulebook link, and review date. Unmatched or unsupported parts can be excluded from validated lineups.
- The full suite passed 98 tests with PostgreSQL enabled. Chromium verified the local inventory flow, the base composition result, and the evidence score for the top lineup.
- Dependencies remain isolated in `.venv`. Captures, database files, private inventory, and credentials remain outside Git. No paid services are enabled.

Requested tooling setup:

- Added Playwright's Python pytest integration to the development dependency group and lockfile. Chromium binaries live under ignored `data/local/playwright-browsers`; an isolated headless launch and DOM assertion passed.
- Installed Impeccable into the personal Codex skills directory from upstream revision `f62fb69834780a3794a15656a1121ed51e915c05`. The skill becomes available on the next chat turn. No automatic hooks or product redesigns were initiated.

Remaining project milestones:

- Extend composition checks to modular and integrated configurations and event-specific optional rules. Physical inspection remains an event judge's responsibility.
- Expand the selected evidence cohort with traceable stage verification and coverage reporting.
- Evaluate ranking quality on a chronological holdout before making quality claims.
- Confirm reuse/redistribution terms before publishing captured datasets.
- AWS and model-backed explanations remain later work under the hard $0 budget.
