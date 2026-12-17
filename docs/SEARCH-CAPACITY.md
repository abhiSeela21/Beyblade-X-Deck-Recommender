# Exact search capacity — December 17, 2026

The application's `POST /recommendations` endpoint uses an assembly-aware wrapper
which retains `app.domain.capacity.recommend_capacity` for conventional inventories.
Mixed inventories use the same exact search with component quantity accounting.
[Integrated/CX behavior and limits](ASSEMBLY-SUPPORT.md).
The frozen `recommend` function remains unchanged and is still used by offline
evaluations. Frozen evaluation settings, training, inventories and scoring are
unchanged; this work does not run or assess any holdouts.

For inventories above the existing 5,000-candidate cap, search supported reported
builds using the existing exact optimizer and its 200,000-node budget. Return the
result only if it supplies the entire requested number of fully reported decks.
Otherwise use `large_search.search_large`, which searches the full supported
Cartesian space, including unreported builds. Small inventories use the original
optimizer directly.

This restriction is exact under the current objective: every deck containing
three reported builds outranks every deck containing an unreported build.
Consequently, if there are enough fully reported decks to fill the requested
results, unreported candidates cannot enter those results. Removing them preserves
the relative traversal order among reported candidates and thus the stable ties.
Ambiguous normalized part names bypass this certificate because its input ordering
can differ from the restricted search's initial ID ordering. Full search preserves
the original product/input order when normalized names tie.

This certificate requires enough distinct legal **decks**, not merely one legal
trio or enough individually reported combos. Existing catalog, inventory, physical
identity, integrated-build and rules checks remain in force. The path accepts no
custom scorer; the proof does not extend to Blade + Bit or blended scoring.
It introduces no top-K candidate heuristic.

## Full search when reported decks are insufficient

Full search materializes every supported build, up to 250,000 candidates, and
sorts by the same reported flag, distinct-event support and stable normalized
names as the frozen optimizer. It traverses decks in the same depth-first order.
Once the requested results are filled, it discards a branch only when an upper
bound cannot beat the worst retained score. Later equal-score decks lose the
existing traversal-order tie break.

At a branch, the bound takes the first needed candidates compatible with already
selected identities, ignoring conflicts between those future candidates. This
relaxes constraints, so it cannot underestimate the achievable score. In each
loop, the sum of the next needed sorted scores supplies a monotone upper bound;
once it cannot improve the results, later iterations cannot improve them either.
No candidate is dropped merely for low support or a missing report.

The full-search budget defaults to 200,000 work units, counting recursive visits,
bound scans and candidate iterations. Candidate construction/sorting is bounded
separately by the 250,000 ceiling. The reported-candidate phase retains its own
original 200,000-node budget. Exceeding either full-search limit returns an explicit
failure with no partial decks. Difficult conflicts can still exhaust this budget.
Integrated builds remain unsupported; zero-evidence builds remain labeled
`unreported_in_scope` and receive stable ordering rather than performance scores.

Successful capacity results retain the full Cartesian `candidate_count` and add
`search_space`, identifying the strategy, searched candidate count and number of
certified fully reported decks. Full-search results identify `exact_full_candidates`
and expose full candidate count and work consumed.

## Repeatable public-catalog check

This benchmark covers conventional capacity only, not the new mixed-assembly
endpoint's full candidate space. See [assembly support](ASSEMBLY-SUPPORT.md).

Run from the repository root:

```sh
rtk proxy .venv/bin/python -m scripts.check_search_capacity
```

The script reads the committed frozen training and catalog, assigns synthetic
quantity one to every catalog part, and prints results without reading private
inventory, accessing the database or writing files. On December 17, the frozen
reference returned `search_limit`; the conventional capacity path returned three fully
reported decks with event supports 26, 23 and 23. The full supported space contained 183,612 builds;
the certified search used 99 reported candidates. This is a capacity result on
training evidence, not a claim of improved recommendation quality.

Tests compare ordered top-three results against independent exhaustive enumeration
and the original optimizer. They also cover incomplete certificates, duplicate
event rows, unverified rules, integrated components, ownership, ambiguous name
ties and node-limit failures.

Endpoint tests cover CSV import of 54 owned catalog parts (5,832 possible builds),
three results, saved-response metadata, cited explanations and direct composition
validation for every returned deck. Cases with zero through four reported builds
verify both strategies, including mixed reported/unreported alternatives.

Validation after the sparse-evidence extension: all 201 project checks passed
with PostgreSQL and Chromium enabled, with no skips. An additional untracked local
oracle suite supplied 201 passing checks, for 402 total in the workspace run.
Coverage includes CSV import, browser persistence,
visible results/citations, sparse-evidence error handling and isolated PostgreSQL
schemas. The existing server was reachable outside the sandbox; the initial
sandboxed connection check had incorrectly suggested it was unavailable. Two
dependency deprecation warnings remain. Ruff lint and formatting passed for all
application, script and test files.

A synthetic broad-catalog run with all evidence removed completed over 183,612
candidates in approximately 0.9 seconds and 7,092 search work units. It returned
three zero-report decks with unreported labels. This measures capacity only.
