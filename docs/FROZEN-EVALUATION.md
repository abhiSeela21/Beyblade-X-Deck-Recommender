# Reproducible frozen evaluation

This offline pipeline implements the existing [freeze protocol](RECOMMENDATION-FREEZE.md).
It adds no application endpoints, database queries, imports, recommendation changes
or frontend dependencies. Source records, inventory quantities, receipts and results
stay under ignored `data/local/`. The actual independent evaluation has not been run.

## Commands

Run from the repository root using the project virtual environment:

```sh
rtk proxy .venv/bin/python -m scripts.evaluate_frozen verify-freeze
rtk proxy .venv/bin/python -m scripts.evaluate_frozen schema
```

Both commands are safe preparation steps: neither runs a ranker or consumes an
evaluation attempt. `schema` prints the strict JSON collection contract, including
required fields and allowed values. `verify-freeze` checks the pinned snapshot,
original Git bytes, private artifacts and locked Pydantic dependencies.

Once collection is complete, validate a **new** local batch file:

```sh
rtk proxy .venv/bin/python -m scripts.evaluate_frozen validate --batch data/local/post-freeze-batch.json
```

`validate` checks readiness without running rankers or writing a receipt. It is
deliberately strict about completed windows and sample targets; it is not a
partial-collection preview. Schema validation and source verification are different:
humans must still verify that linked events, dates, organizers, stages and decks
are accurately represented. The command makes no network requests.

Only after a valid independent batch exists, the evaluation command is:

```sh
rtk proxy .venv/bin/python -m scripts.evaluate_frozen run --batch data/local/post-freeze-batch.json --output data/local/post-freeze-evaluation.json
```

This consumes the single independent evaluation attempt for this freeze in this
workspace. It must not be used to inspect alternate batches and choose favorable
results. There is no force, resume, settings-override or scoring-promotion option.

Saved validation and metrics can be reproduced without rerunning any ranker:

```sh
rtk proxy .venv/bin/python -m scripts.evaluate_frozen verify-report --report data/local/post-freeze-evaluation.json
```

Commands emit JSON; successful commands return exit code 0, validation/runtime
errors return 1, and invalid CLI syntax returns 2. Validation errors omit source
record values. No result or input file is overwritten.

## Collection contract

The schema is version 1. A batch records its identity, complete date window,
collection-close timestamp, selection method, coverage limitations, explicit
completeness attestations, qualifying events and discovery/exclusion log.

The initial window is December 18–31, 2026. Extensions are complete seven-day
windows, and the first complete window meeting the targets is used. Readiness
requires at least ten events and five organizers. The collector must include all
qualifying events, regardless of their builds, resolve pending discoveries, and
log excluded/incomplete sources. Closing a worldwide date window requires waiting
until noon UTC on the following date, covering the last UTC−12 event date.

Each event includes a canonical namespace identity (e.g. `wbo:<WBOEventID>`, not
the API's local tournament ID), canonical URL, actual event date, date provenance,
organizer identity/provenance, division/edition, report scope, deduplication note,
stage evidence and complete reported three-Bey decks. Timestamped reports require
the actual source-local offset; date-only reports have no invented noon timestamp.
Player IDs are stable anonymous identifiers within each event.

Each deck records placement or null, stage usage, source URL and whether it is a
registered deck, complete stage report or union of builds across matches. Unions
and non-confirmed/non-3on3 usage are retained but excluded from scoring. Duplicate
source rows/player-stage reports and repeated mapped non-chip parts in qualifying
decks must be resolved before evaluation. Shared canonical pages may contain
different editions; duplicate page/date/edition identities are rejected.

Each build retains its exact source text and physical component list. A component
has a role, exact source name, canonical normalized name and nullable
`frozen_part_id`. IDs refer to physical identities in the **frozen snapshot**, not
upstream typed IDs or a newly seeded application's database IDs. When an ID is
provided, its role and `normalized_name` must exactly match the frozen catalog
record's `kind` and `name`. Leave out-of-catalog mappings null; never invent IDs.

Constructions are labeled `conventional`, `simple`, `integrated_blade`,
`combined_bit`, `cx`, `cxe` or `unknown`. Integrated builds omit a separate ratchet.
Modular layouts require their declared components; omission of a ratchet requires
a mapped combined bit. Uncertain constructions remain explicitly unknown.
Integrated, CX, Simple and unmapped builds remain in the collected batch and the
event denominator but cannot be scored by the three conventional frozen methods.
Every exclusion is counted and linked to event, source row and build index.

## Frozen execution and report meaning

The committed snapshot is pinned by SHA-256. Original code is read from local Git
commit `4ad327b` and checked against every recorded code/registry hash. Formatting
changes in the current working tree are reported but are not executed. The
original models, rules, ranker and core scorers run in a temporary package under
an isolated Python process. Database connection variables are removed.

Frozen inventories and other private checkpoint files must match their recorded
checksums. The original dependency lock and installed Pydantic versions must match.
Python build information, runner/launcher hashes and complete input provenance are
recorded. No formulas, training incidence, candidate gates or search limits are
selected from held-out results.

The prediction process receives frozen training/catalog/inventories only. It runs
current exact scoring, Blade + Bit shares, and the fixed factored k=3 blend once
per frozen profile. The blend's exact-training-report gate remains in place.
Production candidate/node failures are preserved as failures, with metrics null.
An optional certified offline exact-current result is separately labeled and never
replaces a failed production result. No top-K pruning or application capacity path
is substituted into this comparison.

A separate process computes post-test hindsight diagnostics over all buildable
conventional builds and over training-reported builds. Their objective is coverage
then support, not maximum distinct-event hit rate. Diagnostic search failures are
also reported. Hindsight is not a new predictor or a basis for changing weights.

Report schema version 1 contains `provenance`, `runner_sha256`, `batch_sha256`,
`batch_source`, the preserved `batch`, `validation`, `predictions`,
`hindsight_results` and `summary`. The summary includes:

- Matched combos out of three and `combo_coverage` as a 0–1 fraction.
- Distinct combo/event support, events hit and 0–1 event-hit rate.
- Paired per-event support differences; missing comparisons are null after failures.
- Per-organizer metrics and organizer/event coverage.
- Hindsight metrics, separately labeled offline diagnostics, exclusions and failures.

Multiple players/stages reporting the same combo in one event contribute one
combo/event support. Events with only unsupported builds still count in the event
denominator. Reports measure recurrence in selected reported builds, not battle
win rates, complete-deck recurrence or general tournament performance.

Before any ranker executes, the runner atomically reserves a receipt at
`data/local/frozen-evaluation-receipts/<snapshot-sha256>.json`. Successful, failed
and interrupted attempts all block accidental reruns. New reports and receipts
are published atomically with private file permissions. An interrupted attempt
needs explicit protocol/receipt review; the tool never deletes or resets it.
Do not remove a receipt to try another batch. `verify-report` authenticates the
receipt/report/input hashes and recomputes metrics from saved predictions. It does
not perform a second prediction or hindsight search. Preserve the input files,
receipt and exact runner version for verification.

## Frontend integration handoff

Antigravity can continue the Meta/Combo Finder work independently. This package
uses `app/frozen_eval/`, its standalone script and dedicated tests; it does not
edit `main.py`, `repository.py`, templates, static assets or web contracts. Reports
remain private local artifacts and are not served by the app.

For reviewing the combined product, Antigravity's handoff should include endpoint
URLs/query parameters, representative JSON responses, changed files/commit IDs,
counting units and date semantics, empty/error responses, and browser test results.
Mixed 2/3/5/6-component builds and Simple-ratchet cases should be included. Inventory
inspection/deep links must leave owned quantities unchanged. The Meta explorer's
relative imported-data window is separate from this fixed independent-test window.
Current application part IDs must not be silently treated as frozen catalog IDs.

Existing PostgreSQL/API and Chromium inventory-to-results regression tests verify
the unchanged application surface. Once Antigravity's first slice is available,
its API-contract tests and browser tests should run against the same checkout.
Until then, passing existing flows establishes regression safety, not verification
of frontend code that has not yet been delivered.
