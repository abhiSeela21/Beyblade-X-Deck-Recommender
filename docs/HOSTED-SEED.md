# Shared catalog and tournament seed

Task 03.3 prepared a private source manifest and rehearsed the import with
synthetic data on PostgreSQL 17.11. The live transfer requires separate owner
approval and a documented basis for hosted reuse of each source.

## Source manifest

The private candidate under `data/local/hosted-seed-03-3/` contains two
normalized snapshots and `manifest.json`. The manifest records SHA-256
digests, source event IDs, the stage registry digest, input paths, and expected
totals. The source checks below ran offline against the candidate files.

| Import order | Reviewed inputs | Typed mappings | Events | Observations |
| --- | --- | ---: | ---: | ---: |
| `wbo.json` | 45 reports matched to `data/verified_stages.json` across 27 local captures, plus the three approved ingestion batches containing eight reports | 289 | 53 | 504 |
| `ai-athlete-cup.json` | Five reviewed editions from `ai-athlete-normalized.json` | 23 | 5 | 15 |

The WBO captures agreed on the catalog. All 23 Ai no Athlete Cup mappings
matched existing WBO physical identities and configurations. Expect **289
physical parts, 312 source mappings, 445 aliases and 242 distinct builds**.
The importer's `parts_created` counter counts new source mappings.

The candidate covers 58 available reports with 519 observations. Of these,
512 observations in 58 events qualify for the eligible Explorer dataset.
The broader dataset includes seven additional observations. The 519 rows
contain 424 three-component builds, 68 two-component builds, nine five-role
CX builds and 18 six-role CX Expand builds. The two pending event records
from the historical LAN checkpoint fall outside this seed. Keep the independent
evaluation window beginning December 18, 2026 separate.

The source files retain native IDs, stage citations, local dates, placements
and reported roles. The Japanese edition timestamps retain their documented
noon placeholders. See [local ingestion](TOURNAMENT-INGESTION.md) and
[source notes](SOURCES.md) for the review and reuse constraints.

## Scratch results

Run from the repository root with PostgreSQL 17 binaries and the project
virtual environment. The runner starts a private Unix-socket cluster, applies
the checkout's Alembic head, and removes the cluster on exit. The optional
`--regression` flag also runs the full suite in a separate scratch database.

```sh
rtk proxy .venv/bin/python -m scripts.rehearse_hosted_postgres \
  --pg-bin /opt/homebrew/opt/postgresql@17/bin --seed
```

| Synthetic check | Result |
| --- | --- |
| Review | Both previews rolled back completely. The same source event and part IDs in two namespaces stayed distinct. |
| Initial import | WBO created 15 mappings, two events and seven rows. Ai no Athlete Cup added eight mappings, one event and two rows. The catalog retained 15 physical parts and 30 aliases. |
| Builds and Explorer | Six builds covered conventional, integrated, CX and CX Expand layouts. Blade Meta and Combo Finder agreed on two eligible events with eight observations and three broader events with nine observations. All source and stage citations and local dates matched. |
| Recommendations | Each profile produced three legal decks within its synthetic inventory. Both top decks matched three reported builds. Summing distinct-event support per build gave four for the conventional deck and five for the mixed deck. |
| Replay | Both sources created zero mappings, events and observations. Every shared row, Explorer total and returned lineup matched the initial import. Each apply recorded its own audit entry. The separate runtime login read identical shared rows and passed the privilege checks. |

The scratch runner opts into synthetic review and import only inside the
disposable cluster. The regular CLI rejects synthetic snapshots.

## Operator procedure after separate transfer approval

1. Confirm the approved source scope and reuse rights. The current snapshots
   record local use only. Prepare new reviewed copies with the confirmed hosted
   reuse basis, keep the originals private, and approve the new digests before
   transfer. Use the filenames below for the approved copies in a new private
   directory. Compare the offline output against the approved manifest, including
   every event ID and hash. Stop on any difference.

   ```sh
   rtk proxy .venv/bin/python -m scripts.hosted_seed \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   ```

2. Check the Free plan and usage, suspend other writers, and take a verified
   backup of the empty target. On the operator machine, supply the same direct
   `deck_scout_owner` URL from private secret storage as
   `NEON_DIRECT_DATABASE_URL` for every command in steps 2–5.
   Set `SSL_CERT_FILE=/etc/ssl/cert.pem` on the operator Mac. Confirm the
   project, branch, and direct endpoint against the [connectivity record](NEON-CONNECTIVITY.md).
   Each command validates the direct URL, TLS, schema ownership and installed
   Alembic revision against the current checkout before using the database.

   ```sh
   rtk proxy .venv/bin/python -m scripts.hosted_seed --preflight \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   ```

3. Run the commands individually, in order. Keep each output in a new private
   receipt directory. Inspect each review before applying its source. Match
   dates, report and stage links, status, placements and physical roles to the
   approved files. Require zero removals, no incomplete layouts, and the
   mapping/event/observation counts in the manifest. Compare the apply counts
   with the preview. Each source commits independently. If a step fails, stop
   and reconcile the audit and committed rows before resuming.

   ```sh
   rtk proxy .venv/bin/python -m scripts.hosted_seed --review wbo \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   rtk proxy .venv/bin/python -m scripts.hosted_seed --apply wbo \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   rtk proxy .venv/bin/python -m scripts.hosted_seed --review ai-athlete-cup \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   rtk proxy .venv/bin/python -m scripts.hosted_seed --apply ai-athlete-cup \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   ```

4. Verify the imported rows in a read-only transaction. Save the result privately.
   Check the counts above and the conventional and mixed recommendations. The
   verifier derives both inventories from reported builds, checks deck legality
   and independently counts distinct source events for every recommended build.

   ```sh
   rtk proxy .venv/bin/python -m scripts.hosted_seed --verify \
     data/local/approved-seed/wbo.json data/local/approved-seed/ai-athlete-cup.json
   ```

5. Recheck the hashes. Repeat step 3 with the same files, requiring zero creations
   and zero removals for both previews and zero creations for both imports.
   Repeat step 4 and compare the complete verification outputs. Record the four
   audit IDs and both receipts privately. Stop on any discrepancy before opening
   access. Remove the operator URLs from the process environment when finished.
