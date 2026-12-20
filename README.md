# Beyblade X Deck Scout

A local Beyblade X collection and deck-building app. Enter the parts you own,
generate three-Bey lineups under the app's supported rules, and see which
tournament reports support each exact build.

## What works today

The local base app is complete. The [roadmap](#roadmap) covers the independent
evaluation and the next features for a hosted release.

- **Builder and inventory.** Import CSV or enter quantities, save your collection
  in the browser, and rank lineups within owned quantities. The app supports
  conventional, integrated, CX, CX Expand, and source-confirmed Simple layouts.
  Inspect a reported build to see its exact parts and which ones you own.
  [Assembly support](docs/ASSEMBLY-SUPPORT.md).
- **Tournament Explorer.** Blade Meta compares report frequency and event support.
  Combo Finder searches exact builds by physical role, part, and report scope.
  Blade Details adds catalog specs, aliases, build breakdowns, and reporting
  trends. Bookmarks restore selections and filters. Citations show the source,
  placement, and reported stage usage for individual observations.
  [Blade Meta](docs/META-API.md) · [Combo Finder](docs/COMBO-FINDER-API.md) · [Blade Details](docs/BLADE-DETAILS-API.md).
- **Reviewed report ingestion.** Prepare and rehearse WBO or Ai no Athlete Cup
  snapshots locally, then import them into PostgreSQL. Verified replays preserve
  event and observation IDs without creating duplicates.
  [Ingestion guide](docs/TOURNAMENT-INGESTION.md).
- **Deterministic recommendations.** The exact-combo ranker is the default.
  It prioritizes the number of reported builds in a lineup, then distinct-event
  support for each build. Saved recommendations include explanations linked to
  the evidence.

At the December 20, 2026 local checkpoint, the database contained **60 events,
519 reported build observations, and 242 exact build records**. The eligible
3on3 dataset contained **58 events and 512 observations**. A fresh install
includes sample parts for draft previews. Private inventory, captures,
credentials, and database contents stay outside Git.

## Run locally with Docker

Requires Docker Compose. Copy `.env.example` to `.env` and replace its password placeholder with a local alphanumeric password. Then:

```sh
docker compose up --build
```

Open [Deck Scout](http://127.0.0.1:8000). The startup script applies migrations and installs generic sample parts. Click **Load sample** to generate draft previews from the sample alone. Import a WBO catalog locally to use the verified composition profile with matched parts. Both published ports bind to loopback only.

Stop with `docker compose down`. The database volume survives; do not remove it unless you intend to discard local data.

## Run with a project virtual environment

Requires Python 3.13+, uv, and a running PostgreSQL database. Create the environment **before** downloading dependencies:

```sh
uv venv --python 3.13
uv sync --frozen
```

Set `DATABASE_URL` to your local PostgreSQL connection URL. For example, add the following to your private `.env`, replacing the password placeholder:

```dotenv
DATABASE_URL=postgresql+psycopg://scout:YOUR_LOCAL_PASSWORD@127.0.0.1:5432/scout
```

Then run:

```sh
uv run --env-file .env alembic upgrade head
uv run --env-file .env python -m app.cli seed-sample
uv run --env-file .env uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dependencies install into `.venv`; the lockfile is checked in. Never put real connection URLs or credentials in tracked files.

## Load your collection

Use **Import CSV** in the app. The required columns are:

```csv
Item,Type,Qty
Dran Sword,Blade,1
3-60,Ratchet,1
Flat,Bit,1
```

UTF-8 BOMs, CRLF line endings, and additional columns are supported. Editorial `Status` and `Notes` columns are ignored; they never become evidence or scoring inputs. Use `Blade (built-in ratchet)` for an integrated blade or `Bit (combined)` for a combined ratchet/bit. CX inventory accepts separate `Lock Chip`, `Main Blade`, `Metal Blade`, `Assist Blade` and `Over Blade` rows with catalog names. Complete CX names are not automatically split into presumed owned parts. [Assembly support and limits](docs/ASSEMBLY-SUPPORT.md).

Quantities persist in browser storage. CSV import stores catalog names and configuration markers in the local database. It does not store the original file or editorial notes. Browser quantities are matched by typed names so a database rebuild cannot accidentally assign them to unrelated part IDs.

The imported catalog can be searched or filtered to owned parts. The application builds three complete Beys and checks component identities and owned quantities. Basic lock chips may repeat when you own enough copies; metal chips may appear once each. Integrated parts omit the separate ratchet. The verified profile applies WBO part equivalences and excludes Metal Needle. Simple ratchets are supported; ClockMirage requires a confirmed Simple ratchet and an ordinary bit. [Compatibility and sources](docs/SIMPLE-RATCHETS.md).

## Capture, review, and import tournament reports

These commands make external requests only when explicitly run. Startup and browser visits make no WBO requests.

```sh
uv run python -m app.cli capture-wbo --page 1 --per-page 5 --combo-limit 1
```

This fetches the catalog, one tournament page, and at most one X event's combo report. It prints a capture directory under ignored `data/local/wbo/`. Player names and IDs are removed from combo captures. The manifest records coverage and individual failures. HTTP 404 is not interpreted as confirmed absence.

To capture a specific verified event, use the documented title filter:

```sh
uv run python -m app.cli capture-wbo --search 'Beyblade Dojo Series#10' --per-page 5 --combo-limit 1
```

Review the capture and establish the basis for local use. Prepare a normalized
snapshot, preview its database effects, and apply it after review.

```sh
uv run python -m app.cli prepare-wbo-snapshot \
  data/local/wbo/CAPTURE_DIRECTORY data/local/verified-snapshot.json \
  --stages data/verified_stages.json \
  --reuse-basis "Describe the actual basis and scope of your permitted use here"
uv run --env-file .env python -m app.cli review-snapshot data/local/verified-snapshot.json
uv run --env-file .env python -m app.cli import-snapshot data/local/verified-snapshot.json
```

Capture and import are separate so the same source snapshot can be replayed without more network requests. Replaying a successfully imported real capture was verified to create **zero** additional source parts, tournaments, or observations. Captures and imported database records are not bundled with the repository. Public API access has been verified; redistribution terms have not.

Battle configuration is not present in the observed list response. Do not infer 3on3 from `Format = 10`. The checked-in `data/verified_stages.json` registry contains reviewed WBO events keyed by **WBOEventID**. Each entry includes the exact event title and URL, verification source, review date and method, and a label for each verified stage. Snapshot preparation checks the title and canonical URL against the capture before assigning stage eligibility. Code `1` means 3on3. Only matching observation flags and confirmed stages qualify for the primary score. Other reports are available in the broader Explorer dataset.

You can supply a separately reviewed registry with `--stages data/local/stages.json`; it must follow the same provenance schema. A source URL alone is insufficient. Later API refreshes preserve independently verified stage metadata. The evidence browser displays the recorded labels and verification links.

Legacy API links such as `Thread-Rippers-Riot-II--130208` resolve against `https://worldbeyblade.org/`. Their embedded event ID must match `WBOEventID`. A reviewed registry supplies the matching absolute URL and the organizer's stage-verification source. The original API link remains in the stored raw metadata. This normalization also works when replaying existing captures.

When eligible data is available, the UI offers **Rank my lineups** and shows per-combo event counts. The composition result applies the base rules to catalog-backed parts. Physical condition and event-level optional rules are checked at the tournament. Zero-evidence ties are explicitly labeled.

To author a normalized, manually verified WBO or Ai no Athlete Cup snapshot:

```sh
uv run python -m app.cli snapshot-schema data/local/snapshot.schema.json
```

The schema requires provenance and a reuse basis. Once the snapshot is ready,
run the same review and import commands shown above. The review shows exact
physical roles, stages, and any rows a correction would remove, then rolls
back the rehearsal. [Correction and replay workflow](docs/TOURNAMENT-INGESTION.md).

## How results are calculated

1. Generate combinations of supported owned blades, ratchets, and bits, including unreported combinations.
2. Use the shared validator and backtracking to enforce quantities and cross-combo restrictions.
3. Prefer more reported combos in a lineup, then sum each combo's distinct eligible event count.
4. Break remaining ties with stable candidate ordering. When every score is zero, ordering carries no performance information.

Repeated player observations and `First = true, Finals = true` count once per combo/event. The same event may support multiple different combos, so the sum is **combo-event support**, not distinct events for the entire lineup. Reports do not establish that the three combos appeared together, win rates, matchup strength, or balanced roles.

Each saved recommendation retains its inputs, evidence links/counts, ruleset ID, and scoring version. `/recommendations/explain` returns a deterministic summary of the saved result; no model calls or token charges occur.

The recommendation endpoint handles inventories above 5,000 possible builds by
first checking reported combinations, then searching the full supported space
when necessary, including unreported builds. Full search supports up to 250,000
candidates with a bounded work budget; difficult cases still return a search-limit
message. Scoring is unchanged; offline frozen evaluations retain the original
optimizer. [Search capacity and limitations](docs/SEARCH-CAPACITY.md).

## Evaluate rankings on later events

For the pre-registered independent post-freeze comparison, use the separate
[frozen evaluation pipeline](docs/FROZEN-EVALUATION.md). Its preparation and
validation commands do not run rankers; the real evaluation waits for a complete
verified batch. The database-backed historical experiments below are separate.

With imported evidence and a local inventory CSV, run a read-only evaluation against the database:

```sh
uv run --env-file .env python -m app.cli evaluate-holdout /path/to/inventory.csv \
  --cutoff 2026-11-29 --cutoff 2026-12-05 --cutoff 2026-12-06 \
  --cutoff 2026-12-12 --through 2026-12-13 \
  --random-trials 500 --seed 0
```

Dates are UTC. The ranker uses events strictly before each `--cutoff`. Later events through the inclusive `--through` date score the top lineup. Omitting `--through` includes all later imported events. Both windows need an eligible event with a conventional three-part report. Repeat `--cutoff` for multiple splits, which may have overlapping holdout windows. The command uses the current catalog and inventory and makes no external requests or database writes.

All methods use the same inventory and base composition rules. Three baselines accompany the production ranker.

- Stable ordering builds a lineup with evidence disabled.
- Part popularity counts distinct training events containing each part. For each component category, it selects the three most popular owned parts with distinct rule identities, breaking ties by normalized name and ID. It pairs parts by their position in those lists.
- Random sampling draws three distinct part IDs per category uniformly, pairs them in sampled order, and rejects lineups that fail the shared validator. Repeated valid draws are allowed. The fixed seed makes the requested number of accepted trials reproducible against the same database and inventory. Trial counts range from 1 to 10,000. Highly constrained inventories can exhaust the sampling budget and produce an explicit error.

The random summary includes means, observed ranges, and the fraction of sampled lineups matching or exceeding the production ranker on each holdout metric. These fractions describe this sample of valid lineups. The current catalog and inventory are retrospective inputs, and the selected event cohort has limited coverage.

The JSON result includes the event IDs in each window, the count of held-out combos buildable from the inventory, and the number of selected combos and combo-event pairs seen later. A match is a repeat report of an exact combo. It measures reporting recurrence. [First holdout results](docs/PROGRESS.md#chronological-holdout--december-15-2026)

## Evaluate across organizers

For disjoint test windows and equal weighting of known announcement accounts, add these options to `evaluate-holdout`:

```sh
uv run --env-file .env python -m app.cli evaluate-holdout /path/to/inventory.csv \
  --cutoff 2026-11-29 --cutoff 2026-12-05 --cutoff 2026-12-06 \
  --cutoff 2026-12-12 --through 2026-12-13 --disjoint-windows \
  --organizers data/verified_organizers.json --random-trials 500 --seed 0
```

Each test window ends the day before the next cutoff, with the last ending at `--through`. Training expands using strictly earlier events. Each event appears in one test window and can become training evidence for a later window. Windows without eligible events produce an explicit error.

The additional `organizer_generalization` result evaluates each account separately against its later events, removing all that account's earlier reports from training. Macro averages give each tested account equal weight and report matched-combo fractions and combo-event support per test event. Random results use the same 500 valid draws and seed within each account evaluation. Accounts without earlier evidence from other known accounts are reported as skipped. Events missing a reviewed account are excluded from both training and testing in this comparison and listed by ID. The ordinary chronological result includes them.

The reviewed mapping uses WBO event ID strings as keys and public announcement account ID strings as values. In the historical comparison, it covered 32 of 40 eligible events across 28 distinct accounts. Announcement accounts can represent organizer teams. [Source verification](docs/SOURCES.md) · [Disjoint-window results](docs/PROGRESS.md#disjoint-windows-and-organizer-generalization--december-15-2026).

## Compare scoring variants

To compare experimental scores in the same chronological and organizer tests, add `--compare-variants` to the command above. A reviewed `--organizers` mapping is required. Settings are fixed for each run.

- Recency keeps reported-combo coverage first, then sums event weights with a 14-day half-life measured from the cutoff UTC date. Each weight is rounded to millionths before optimization.
- Organizer diversity keeps reported-combo coverage first, then sums the distinct known announcement-account count for each selected combo. Events with unknown accounts contribute to coverage and are listed in the output, with zero account support.
- Part-level evidence maximizes the sum of each selected part's distinct training-event count, then exact-combo event support. With three parts per combo and three combos per lineup, this gives the same ordering as average part support. It can select unreported combinations. This optimizes pairing under the shared composition constraints, while the part-popularity baseline pairs its selected parts by position.

All scores use the shared bounded optimizer, composition validator, and stable tie ordering. Output metrics retain raw distinct-event counts, and organizer exclusion is applied before calculating variant scores. [Variant comparison results](docs/PROGRESS.md#scoring-variant-comparison--december-15-2026)

The experimental `--compare-alternatives` selector preserves the first lineup
and exact-combo reporting coverage while limiting overlap between later
alternatives. Five test reports showed extra variety with no additional held-out
matches. [Method and results](docs/DIVERSE-ALTERNATIVES.md).

## Verify changes

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run python scripts/check_secrets.py --staged
```

Without `TEST_DATABASE_URL`, PostgreSQL cases are explicitly skipped. Set it to an isolated local database to exercise both backends:

```sh
TEST_DATABASE_URL="$DATABASE_URL" uv run pytest -q
```

PostgreSQL tests create and remove uniquely named test schemas, leaving application tables alone. Tests cover exhaustive-search agreement, duplicate restrictions, insufficient inventory, unsupported configurations, typed-ID collisions, alias ambiguity, idempotent imports, stage eligibility, corrections, transactional rollback, failure preservation, request validation, and bounded upstream retries. An integration test imports reports and verifies nonzero inventory rankings, duplicate-event deduplication, unverified-stage exclusion, saved results, and cited explanations. No test makes a live WBO request.

The GitHub Actions workflow runs lint, formatting, secret checks, migrations, and PostgreSQL tests. Credentials there are disposable CI-only values. `.env`, private keys, `data/local/`, `.venv`, and database files are ignored; the secret checker also rejects common credential patterns and forbidden staged paths. It is a safeguard, not proof that arbitrary content is safe to publish.

## Browser testing and design tools

[Playwright's official Python pytest integration](https://playwright.dev/python/docs/intro) is included in the development dependencies and installs into `.venv`. Browser binaries are separate and stay in ignored local storage:

```sh
uv sync --frozen
export PLAYWRIGHT_BROWSERS_PATH="$PWD/data/local/playwright-browsers"
uv run playwright install chromium
uv run playwright --version
```

Run the browser suite with the same `PLAYWRIGHT_BROWSERS_PATH`:

```sh
uv run pytest tests/browser -q --run-browser --tracing retain-on-failure --screenshot only-on-failure --output data/local/browser-test-results
```

These checks use a temporary database and synthetic tournament fixtures. They cover CSV import, browser persistence, ranking and citations, narrow layouts, keyboard controls, and error recovery. Ordinary pytest runs skip browser cases. To run the full suite with PostgreSQL and Chromium, set `TEST_DATABASE_URL` and pass `--run-browser` without the `tests/browser` path.

[Impeccable](https://github.com/pbakaus/impeccable) is installed as a personal Codex skill, outside this repository, for future UI/UX work. Its skill bundle was pinned to upstream revision `f62fb69834780a3794a15656a1121ed51e915c05`; the launcher verifies its native engine against the bundled checksum manifest. Automatic design hooks and UI redesigns are not part of this installation step. Newly installed skills become available on the next chat turn.

## Roadmap

1. **Maintain tournament evidence.** Review each new batch, verify source and
   stage citations, and confirm duplicate-free replay. Confirm redistribution
   terms before publishing any captured dataset.
2. **Complete the independent evaluation.** This remains pending. Collect the
   full verified post-freeze batch and keep it outside production training.
   After validation, run the three frozen ranking methods once. Keep the current
   exact-combo ranker unless the independent results establish a consistent
   improvement. [Evaluation protocol](docs/RECOMMENDATION-FREEZE.md).
3. **Add accounts and cross-device inventory.** Implement sign-in, private
   inventory ownership, server-side saving, and synchronization.
4. **Prepare hosting.** Choose the smallest architecture that supports the app,
   PostgreSQL, authentication, backups, and monitoring. AWS remains a hosting
   proposal. Implementation depends on resolving the hard $0 budget.
5. **Integrate a read-only agent.** Let users ask about their own inventory,
   recommendations, legality results, and cited evidence. The existing ranker
   and legality validator remain authoritative.
6. **Polish for release.** Improve onboarding and product presentation, then
   consider theme options and part sprites with documented reuse rights.

See the [project handoff](docs/NEXT-CODEX-HANDOFF.md) for implementation details
and the latest verification checkpoint.
