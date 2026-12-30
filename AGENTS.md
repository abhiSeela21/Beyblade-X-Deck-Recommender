@/Users/cream3.14/.codex/RTK.md

# Project handoff

For the BeyBuilder redesign, start with the local
[Release 1 implementation plan](docs/BEYBUILDER-RELEASE-1.md). The owner
chose the UI redesign first, then the AI agent, then Release 2. Keep the
current deployment unchanged until separately authorized. The planner is
local to this workspace and may be absent from a fresh checkout.
Use the [Release 1 checkpoints](docs/BEYBUILDER-RELEASE-1-CHECKPOINTS.md)
to resume at the first unfinished, unblocked task. Record verification and
the next checkpoint in its local session log.

Release 1 architecture approved in Q51: migrate the interactive UI to React,
TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide React, Zustand, TanStack
Query, Recharts and Motion. Keep FastAPI and PostgreSQL. Limit server changes
to shell configuration, asset delivery, security headers and build integration.
Preserve API contracts, scoring, rules, database schema, auth and inventory
behavior. Verify parity before switching the entry point. No AI or Release 2
features in this migration.

Last updated: December 19, 2026. Treat the dates and counts below as a historical
checkpoint; verify current runtime and repository state before making claims.

For the latest product checkpoint, Antigravity coordination, and remaining work,
read [the next-chat handoff](docs/NEXT-CODEX-HANDOFF.md) before acting on the
historical milestones below.

## Working rules

- Prefix every shell command with `rtk`; use `rtk proxy` for unsupported commands.
- Use `apply_patch` for edits. Preserve unrelated user changes and `caveman/`.
- Hard $0 budget: no paid services, AWS deployment or paid model calls.
- Do not push or publish without user authorization. Keep private inventory
  quantities, database contents and raw captures outside Git in `data/local/`.
- Do not spawn subagents unless the user or an applicable skill authorizes them.
- Follow current user instructions over this historical handoff.

## Git workflow

- Make a commit after each completed, working step (one feature, fix, or refactor), not one big commit at the end.
- Run the tests before each commit. Don't commit broken code.
- Use short, descriptive messages in the imperative: "Add pagination to club list endpoint".
- Keep each commit to one logical change.
- Never push, force-push, or rewrite history unless I ask.
- Give me a link to the PR.
- Don't commit secrets or .env files.

## Product and ranking decision

Local Beyblade X Deck Recommender: FastAPI, SQLAlchemy/PostgreSQL and deterministic
joint optimization of legal three-Bey decks from owned inventory.

**Tuning is stopped. Keep the current exact-combo ranker as production default.**
Do not resume formula searches merely because another historical miss is found.
The current optimizer already searches jointly; it does not greedily select the
three highest-scoring combos.

Freeze commit: `4ad327b` (local only).
Freeze timestamp: `2026-12-17T00:07:23.006479+00:00`.

Authoritative protocol: `docs/RECOMMENDATION-FREEZE.md`.
Versioned evidence/settings: `data/frozen/recommendations-2026-12-17.json`.
The snapshot contains public derived training incidence, event provenance, catalog,
settings and hashes. Private inventory profiles remain local and are checksummed.

Three frozen methods:

1. Current exact-combo ranker: maximize reported-combo coverage, then distinct-event
   support, with stable ties.
2. Blade + Bit-only shares over distinct exact-combo/event entries.
3. Fixed factored adaptive blend, with `k = 3`:
   `w = n_exact / (n_exact + 3)`;
   `prior = blade_bit_share * global_ratchet_share`;
   `score = w * exact_share + (1 - w) * prior`.
   Candidates must have exact training reports.

The earlier unfactored blend favored unseen ratchet variants and is superseded.
All three methods use conventional Blade + Ratchet + Bit builds. **None can
recommend integrated or CX modular builds.** Preserve those observations without
fabricated ratchets; do not flatten them into conventional builds.

The application now has separate assembly profiles, not part of those three
frozen methods: `wbo-x-3on3-assemblies-2026-12-17` and preview
`wbo-x-assembly-draft-1`. These support complete integrated, CX and CX Expand
builds with unchanged exact coverage/event-support scoring. Basic lock chips may
repeat within owned quantities; metal chips may appear once each. Simple-ratchet
builds now use explicit source flags; ClockMirage requires a confirmed Simple
ratchet and ordinary bit, excluding standard ratchets and combined bits. Missing
metadata remains unsupported. The original rule IDs,
frozen domain models and optimizer are unchanged. See `docs/ASSEMBLY-SUPPORT.md`.

The frozen optimizer retains caps of 5,000 candidates and 200,000 nodes. The
application uses `recommend_assemblies`, retaining `recommend_capacity` for
conventional-only inventories: above the candidate cap it
searches reported candidates only when enough fully reported legal decks certify
the entire requested result set. Otherwise `large_search.search_large` searches
all supported builds, up to 250,000 candidates and 200,000 work units counting
visits, bound scans and loop iterations. Exhaustion returns no partial decks.
Scoring and stable ties are unchanged. Offline frozen evaluations still use the original
optimizer; do not silently substitute the capacity path for those evaluations.
Blade + Bit-only search can also hit limits. No top-K pruning is frozen.
See `docs/SEARCH-CAPACITY.md` for the proof, limits and repeatable public check.

## Completed work and evidence

Recency, organizer diversity, independent part evidence, varied alternatives,
placement scoring and core/blend challengers have not established improvement.
Podium placement is finisher association, not a combo battle-win rate.

Five additional verified WBO reports from distinct organizers added 45 observations.
Current and fixed blend chose the same deck sets across owner, training-top-4,
top-8, top-12 and broad profiles: 1/3 matching combos, one combo/event support,
and 1/5 events hit. Hindsight found better legal decks from training-reported
builds. These outcomes have been inspected and used for error analysis; they are
development data now, not independent validation for a subsequent fix.

The supplied `data/non_wbo_tournament_results.json` is historical research input,
not training: 12 article records, 488 combo entries, 150 matches and 563 battles.
Some dates are publication dates and some records aggregate multiple events.
It needs source-backed event splitting and date correction before use.

Five Ai no Athlete Cup editions were normalized and imported from
`https://bblovea.netlify.app/record/`: 54-1/54-2 (November 29), 55 (December 5),
night 3-1/3-2 (December 8), all in 2026. They added 15 winner-build observations;
four integrated builds remain stored outside conventional scoring. Eleven
conventional observations contribute across four editions. All editions share
one organizer. Current series rules support 3on3; historical bracket/stadium
details are uncertain. Date-only reports use a documented noon-JST placeholder.

Source namespace `ai-athlete-cup` is distinct from `wbo`; reviewed source hosts
must match their namespace. Source-part mappings reuse the physical catalog and
must not overwrite its WBO lifecycle metadata. Replay added zero records.

Frozen training: 23 WBO events plus five non-WBO editions, all before December 12
UTC; 27 events contribute conventional evidence. Rerunning on the same five WBO
holdouts after this import changed neither ranker's deck sets or metrics.
Checkpoint local totals: 50 eligible-stage events, 447 stored observations.

## Next work

Meta API integration: `GET /api/meta/blades` exposes the reviewed read-only
Blade query with validated window/dataset/sort filters. See `docs/META-API.md`
for its JSON contract and counting/date semantics. Codex owns `app/main.py` and
`tests/test_meta_api.py`; Antigravity owns the template, CSS, JS and new Meta
browser tests. Query commits through `0f2633c` and frontend commits through
`dc3bdb5` are integrated locally on `main`, retaining the verified frontend fixes
from `990ff89` while excluding automatic review-loop changes. Full
Blade Meta acceptance passed, including filters, conventional/integrated/CX
drawers, loading/empty/error/retry, rapid-response ordering, mobile layout, browser
Back/Forward and inventory preservation. The visible in-app browser also imported
the owner's actual CSV, preserved quantities through Meta navigation and reload,
and generated three decks using only owned parts within owned quantities. Review
fixed stale filter summaries and history replacement; share bars are proportional.
Combo Finder backend and verified frontend are merged locally into `main`
from `codex/combo-api`; the automatic review loop remains excluded:
`GET /api/meta/combos` filters complete reported builds by all six physical roles,
secondary ratchet/bit IDs, dataset/window and observation/event sort, with explicit
pagination. `GET /api/meta/parts` supplies all-imported picker counts, including
zero-evidence physical parts. See `docs/COMBO-FINDER-API.md` for the contract.
Shared date/eligibility helpers are in `app/explorer_repository.py`; the Meta API
shape and scoring remain unchanged. Simple classifications are projected without
overwriting stored/frozen markers. Denominators precede pagination; dates anchor
to the selected dataset before part filters, not the chosen part's last report.
Codex owns backend modules, `app/main.py`, API tests and docs. Antigravity owns
template, CSS, JS and `tests/browser/test_combo_finder.py`. Private coordination:
`data/local/COMBO-API-HANDOFF.md`; example responses:
`data/local/combo-api-example-20261219T232402577323.json`. The `#combos` frontend
from Antigravity `d0a99ea` was verified with review fixes in `edbad75` on
`codex/combo-api`, then merged to main. Full core Combo Finder/browser acceptance passed: alias and
zero-evidence search, primary/secondary filters, pagination, dataset/window/sort,
integrated/CX roles, Meta links, history and inventory/recommendations. Review
fixed stale role/picker responses, deep-link filter carryover, silent secondary
filter failures and proportional shares. All 567 checks passed. The visible
browser preserved the CURRENT saved inventory, including the user's recent
addition; three recommendations stayed within owned quantities after Finder
navigation and reload. Builder slice `f01e6b3` was previously integrated as
`adf9933`. Antigravity resolved duplicate backend `bda02d3` in `ec5c5ad`; current
backend was preserved. See `docs/NEXT-CODEX-HANDOFF.md` for next-chat details.
The next product milestone is read-only Blade Details: add
`GET /api/meta/blades/{part_id}` and a detail panel with source-backed specs,
aliases, rank/share/event KPIs, complete build breakdowns and coverage-aware
weekly/monthly trends. Keep scoring unchanged and label sparse data honestly.
Finder-to-builder inspection/highlighting and optional theme polish remain later.
Private coordination and an example response are in `data/local/META-API-HANDOFF.md`
and `data/local/meta-api-example.json`. Scoring and frozen artifacts are unchanged.

Antigravity is available for data collection; the user coordinates it. Independent
verification of the five Japanese decks and integrated components is complete.

For independent evaluation, collect at least 10 verified post-freeze 3on3 events
from several organizers (protocol target: five). Include every qualifying event
in the selected window regardless of combos. Save canonical sources, actual event
dates, organizer identities, placements, complete decks, stage usage, integrated
markers and discovery/exclusion logs in a **new** local file. Collection should
not import data, run rankers or modify existing files.

Check the live date and timezone before giving collection instructions. December
18 was a conservative future start for date-only post-freeze events, **not the
current date**. The user objected when that distinction was unclear. Do not claim
future results already exist. December 7–11 collection fills a training gap but
cannot serve as post-freeze independent validation. Follow the freeze protocol
for the post-freeze window; clearly label any different historical experiment.

Once the independent batch exists, validate it and run the three frozen methods
once using frozen training, catalog identities, inventories, rules and settings.
The offline runner is now implemented in `app/frozen_eval/`, with entry point
`rtk proxy .venv/bin/python -m scripts.evaluate_frozen`. Use `verify-freeze` and
`schema` for preparation; `validate --batch ...` checks complete-batch readiness
without ranking. `run --batch ... --output ...` reserves a once-only local receipt;
do not run it until a verified independent batch is complete. `verify-report`
recomputes saved metrics without reranking. Original Git bytes at `4ad327b` are
hash-verified and executed in isolation, not current application code. Preserve
receipts and reports under `data/local/`; never remove a receipt to retry another
batch. No real independent evaluation has been run. See `docs/FROZEN-EVALUATION.md`.
Keep test observations out of training. Report combo coverage, combo/event support,
event hit rate, hindsight support, organizer coverage and search failures.
Without a clear consistent gain, retain current scoring. The next product
improvement is **broad-inventory search capacity**, separately evaluated from
evidence-scoring changes. The certified endpoint path is implemented; sparse
evidence and ambiguous name ties now use the full exact search when needed.
Integrated/CX support is also implemented in the application, with a successful
live owner-inventory acceptance check. Larger inventories and difficult conflicts
can still hit explicit limits. Simple-ratchet support is implemented; further
physical compatibility extensions require their own source verification and tests.
See `docs/SIMPLE-RATCHETS.md` for the compatibility matrix and sources.

## Runtime and verification

- Local database: `postgresql+psycopg://scout@127.0.0.1:55432/scout`.
- Set `DATABASE_URL` for application commands and `TEST_DATABASE_URL` for isolated
  test schemas. Verify PostgreSQL is running; do not assume old sessions survive.
- Use `.venv/bin/python`, `.venv/bin/pytest`, `.venv/bin/ruff`.
- App was served at `http://127.0.0.1:8000/`; check before asserting availability.
- Latest main regression: 567 checks passed (including capacity-oracle
  checks), no skips, two dependency warnings, PostgreSQL and Chromium enabled.
  Ruff lint/format, JS syntax and staged secret checks passed.
  The earlier 518-check branch run also included six automatic-review tests;
  those changes and tests were excluded from the main merge at user request.
- Combo Finder complete branch regression: 567 checks passed, no skips, two dependency
  warnings, PostgreSQL and existing Chromium flows enabled; Ruff lint/format passed.
  Actual-local-DB HTTP smoke checks returned 200 for picker/combos in all six roles.
  Visible browser checks passed live Combo Finder filters/pagination/layouts/links,
  current saved inventory preservation, three owned-only decks and reload.
  The completed branch is now merged locally to main; no push was performed.
- The existing PostgreSQL server was confirmed accepting connections on 55432.
  Sandboxed connection/process checks can hide a running server; inspect status
  outside the sandbox before trying to start a second instance or changing locks.
- Before committing, run appropriate checks and
  `rtk proxy .venv/bin/python scripts/check_secrets.py --staged`.
- Integrated/CX research: `data/local/INTEGRATED-CX-RESEARCH.md`. Live owner
  acceptance: new `data/local/owner-assembly-check-*.json` reports; do not overwrite
  frozen inventories or historical evaluation artifacts.
- Simple-ratchet research: `data/local/SIMPLE-RATCHET-RESEARCH.md`. Application
  classification changes do not change the frozen mapping's `unknown` markers.
- The evaluator adds no web endpoints and does not edit frontend/repository files.
  For parallel frontend integration, obtain the endpoint JSON contract, file/commit
  list, counting/date semantics and browser checks from Antigravity, then run the
  combined checkout's API and browser tests. Evaluation report IDs are frozen
  catalog IDs, not necessarily current application database IDs.

## References and private artifacts

Read the documents relevant to the next task rather than rerunning completed work:

- `docs/PROGRESS.md`, `docs/SOURCES.md`
- `docs/RECOMMENDATION-FREEZE.md`
- `docs/FACTORED-FRESH-HOLDOUT.md`, `docs/FACTORED-GAP-AUDIT.md`
- `docs/CORE-EXPERIMENT.md`
- `docs/NON-WBO-DATA-AUDIT.md`, `docs/NON-WBO-IMPORT-COMPARISON.md`

Private local runners and results include `import_ai_athlete.py`,
`compare_ai_athlete.py`, `ai-athlete-normalized.json`,
`ai-athlete-profile-results.json`, `factored-fresh-predictions.json`,
`factored-fresh-results.json` and `frozen-inventory-profiles.json`, all under
`data/local/`. Preserve frozen artifacts; do not overwrite them when experimenting.
