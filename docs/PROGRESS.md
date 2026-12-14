# Verified-stage checkpoint — December 13, 2026

Work stopped at the owner's requested break. Resume only after the owner asks.

Completed in this step:

- Verified both stages as 3on3 on five live WBO organizer pages. Public source URLs, displayed labels, review date, and event identities are recorded in `data/verified_stages.json`.
- Added documented tournament title/format filters and scoped manual captures.
- Stage imports now validate event title and canonical event URL before assigning eligibility. Stage labels and provenance survive refreshes and can be displayed in the evidence browser.
- Applied the verified stages for Sweaty Sundays #15 (WBO event 134983) to its existing private capture. The import created zero additional parts, events, or observations; it updated eligibility and provenance.
- Focused client, registry, capture, import, and web checks passed, including PostgreSQL import/web tests.

Pending:

- Capture and import the other four verified events, supplying `--stages data/verified_stages.json`. The attempted extra capture was rejected by automatic approval review at the break boundary and was not retried.
- Verify the resulting rankings against the owner's private inventory and record actual evidence counts.
- Restart the local app to load the provenance-display changes, then refresh and test the browser results. Existing displayed results are snapshots and do not update themselves after an import.
- Update README/source-verification documentation and run the full suite after the remaining imports and UI checks.

Full WBO legality verification remains separate and unfinished. Do not remove the provisional-rules label merely because stage evidence is now available.

Local PostgreSQL data and source captures remain under ignored `data/local/`. The original inventory stays outside Git. Dependencies remain isolated in `.venv`; no paid services are enabled.
