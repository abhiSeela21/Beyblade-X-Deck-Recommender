# Local tournament report ingestion

Use one normalized snapshot per reviewed source. The production importer accepts
WBO and the Ai no Athlete Cup and checks that event and stage-source URLs match
the selected namespace. Raw captures and normalized evidence belong under
`data/local/`.

## Prepare a snapshot

For a WBO capture, normalize the downloaded files with the reviewed stage registry
and the actual basis for your local use. This step reads local files and creates
a new snapshot file.

```sh
rtk proxy .venv/bin/python -m app.cli prepare-wbo-snapshot \
  data/local/wbo/CAPTURE_DIRECTORY data/local/verified-snapshot.json \
  --stages data/verified_stages.json --reuse-basis "Record the actual basis for local use"
```

To transcribe a report by hand, generate the schema with
`rtk proxy .venv/bin/python -m app.cli snapshot-schema data/local/snapshot.schema.json`.
For each event, confirm the canonical link, actual occurrence date and timezone,
stable source event ID, and any stage rules against the source. Give each
reported build a stable source row ID. Keep same-day editions distinct. The
`first` and `finals` flags describe reported use of that build. Leave those
flags false when the source only lists a placement and does not identify a stage.
Set a battle type only with supporting evidence. Type `1` is 3on3.

Map each component using its physical role and typed source ID. Use only the roles
present in the original build, including lock chip, over blade and assist blade
where reported. Keep the independent ratchet role absent for integrated and
combined-bit builds. Review incomplete or unsupported layouts against the source
before applying. Preserve missing information when the source is incomplete.

## Review and apply

Set `DATABASE_URL` to the local application database before running these commands.

```sh
rtk proxy .venv/bin/python -m app.cli review-snapshot data/local/verified-snapshot.json
rtk proxy .venv/bin/python -m app.cli import-snapshot data/local/verified-snapshot.json
```

The review runs the same reconciliation as import and rolls back the transaction.
It leaves no report, catalog, or audit rows. PostgreSQL may consume generated
IDs during the rehearsal. Compare source links, event dates, stage types,
observation placements and components with the primary report. A positive
`eligible_3on3_stage` describes stage eligibility alone. The separate
`assembly_status` describes the app's ability to interpret the physical layout.

An available or confirmed-absent snapshot replaces the rows for its named
event, so use a complete report for a correction and check
`removed_source_row_ids`. Pending and upstream-failure refreshes preserve the
previous event and its evidence. The preview shows both incoming and resulting
status. Apply commits the batch atomically and records an import audit. Replay
uses the same source event and row identities.

## Independent evaluation

Reserve the independent evaluation's full collection window, including any
protocol extensions. Keep those reports in the separate collected-batch format
and out of production snapshots, even after the evaluation runs. The production
snapshot schema rejects the collected-batch format. For verification and the
once-only run, use the [frozen evaluation guide](FROZEN-EVALUATION.md).
