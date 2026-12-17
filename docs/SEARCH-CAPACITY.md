# Exact search capacity — December 17, 2026

The application's `POST /recommendations` endpoint uses
`app.domain.capacity.recommend_capacity` for the current exact-combo objective.
The frozen `recommend` function remains unchanged and is still used by offline
evaluations. Frozen evaluation settings, training, inventories and scoring are
unchanged; this work does not run or assess any holdouts.

For inventories above the existing 5,000-candidate cap, search supported reported
builds using the existing exact optimizer and its 200,000-node budget. Return the
result only if it supplies the entire requested number of fully reported decks.
Otherwise return the original unrestricted result, including its search failure.
Small inventories use the original optimizer directly.

This restriction is exact under the current objective: every deck containing
three reported builds outranks every deck containing an unreported build.
Consequently, if there are enough fully reported decks to fill the requested
results, unreported candidates cannot enter those results. Removing them preserves
the relative traversal order among reported candidates and thus the stable ties.
Ambiguous normalized part names fall back to the original optimizer because its
input ordering can differ from the restricted search's initial ID ordering.

This certificate requires enough distinct legal **decks**, not merely one legal
trio or enough individually reported combos. Existing catalog, inventory, physical
identity, integrated-build and rules checks remain in force. The path accepts no
custom scorer; the proof does not extend to Blade + Bit or blended scoring.
It introduces no top-K candidate heuristic. Reported candidate sets can still
exceed the candidate or node cap. Sparse evidence and insufficient alternatives
can still leave broad inventories unsupported.

Successful capacity results retain the full Cartesian `candidate_count` and add
`search_space`, identifying the strategy, searched candidate count and number of
certified fully reported decks. Fallback results retain the original response.

## Repeatable public-catalog check

Run from the repository root:

```sh
rtk proxy .venv/bin/python -m scripts.check_search_capacity
```

The script reads the committed frozen training and catalog, assigns synthetic
quantity one to every catalog part, and prints results without reading private
inventory, accessing the database or writing files. On December 17, the frozen
reference returned `search_limit`; the application path returned three fully
reported decks with event supports 26, 23 and 23. The full supported space contained 183,612 builds;
the certified search used 99 reported candidates. This is a capacity result on
training evidence, not a claim of improved recommendation quality.

Tests compare ordered top-three results against independent exhaustive enumeration
and the original optimizer. They also cover incomplete certificates, duplicate
event rows, unverified rules, integrated components, ownership, ambiguous name
ties and node-limit failures.

Endpoint tests cover CSV import of 54 owned catalog parts (5,832 possible builds),
three certified results, saved-response metadata, cited explanations and direct
composition validation for every returned deck. A sparse-evidence case confirms
that one fully reported deck does not certify three requested results.

Validation after endpoint integration: all 179 tests passed with PostgreSQL and
Chromium enabled, with no skips. Coverage includes CSV import, browser persistence,
visible results/citations, sparse-evidence error handling and isolated PostgreSQL
schemas. The existing server was reachable outside the sandbox; the initial
sandboxed connection check had incorrectly suggested it was unavailable. Two
dependency deprecation warnings remain. Ruff lint and formatting passed for all
application, script and test files.
