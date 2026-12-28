"""Synthetic rehearsal for manual WBO publishing on disposable PostgreSQL 17."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.db import Base, ImportRun, PublishedRefresh, make_session_factory
from app.imports.publish import (
    ApprovalManifest,
    HoldResolution,
    PublishError,
    PublishRequest,
    apply_publish,
    preview_publish,
    verify_publish,
)
from app.wbo.friday import digest as collector_digest
from scripts.rehearse_hosted_postgres import (
    OPERATOR,
    ROOT,
    RUNTIME,
    SHARED,
    alembic,
    connect,
    create_database,
    database_env,
    require,
    snapshot,
    verify_runtime_acl,
)
from scripts.rehearse_hosted_seed import all_rows, fixtures


def synthetic_wbo():
    wbo, _ = fixtures()
    for idx, event in enumerate(wbo.events, 1):
        event.wbo_event_id = idx
    return wbo


def encode_json(value) -> bytes:
    return json.dumps(value, sort_keys=True).encode("utf-8")


def snapshot_bytes(snapshot_obj) -> bytes:
    return encode_json(snapshot_obj.model_dump(mode="json"))


def synthetic_stages(snapshot_obj) -> bytes:
    stages = {}
    for event in snapshot_obj.events:
        entry = {
            "event_title": event.title,
            "event_url": event.source_url,
            "source_url": event.configuration_source_url,
            "verified_on": "2026-12-02",
            "method": "Synthetic verified stage controls for isolated rehearsal.",
            "first_battle_type": event.first_battle_type,
            "finals_battle_type": event.finals_battle_type,
        }
        if event.first_battle_type is not None:
            entry["first_stage_label"] = (
                "3on3 · synthetic first"
                if event.first_battle_type == 1
                else "Counter · synthetic first"
            )
        if event.finals_battle_type is not None:
            entry["finals_stage_label"] = (
                "3on3 · synthetic finals"
                if event.finals_battle_type == 1
                else "Counter · synthetic finals"
            )
        stages[str(event.wbo_event_id)] = entry
    return encode_json(stages)


def synthetic_candidate(snapshot_obj, event, holds):
    used = {(role, number) for row in event.observations for role, number in row.parts.items()}
    return {
        "wbo_event_id": event.wbo_event_id,
        "local_id": event.local_id,
        "title": event.title,
        "event_time": event.occurred_at.isoformat(),
        "timezone": event.timezone,
        "event_date": event.occurred_at.astimezone(ZoneInfo(event.timezone)).date().isoformat(),
        "source_url": event.source_url,
        "lane": "historical",
        "holds": holds,
        "parts": {
            f"{part.kind}:{part.external_id}": {
                "name": part.name,
                "configuration": part.configuration,
                "system": part.raw.get("System", ""),
            }
            for part in snapshot_obj.parts
            if (part.kind, part.external_id) in used
        },
        "observations": sorted(
            (row.model_dump() for row in event.observations), key=lambda row: row["source_row_id"]
        ),
    }


def synthetic_receipt(snapshot_obj, *, overrides=None) -> bytes:
    reports = {}
    for event in snapshot_obj.events:
        key = str(event.wbo_event_id)
        entry = {
            "status": "correction",
            "lane": "historical",
            "holds": [],
            "local_id": event.local_id,
        }
        if overrides and key in overrides:
            entry.update(overrides[key])
        entry["revision"] = collector_digest(
            synthetic_candidate(snapshot_obj, event, entry["holds"])
        )
        reports[key] = entry
    return encode_json({"status": "complete", "reports": reports})


def make_request(
    snapshot_obj,
    *,
    receipt_bytes: bytes | None = None,
    stages_bytes: bytes | None = None,
    allow_synthetic: bool = True,
    **approval_overrides,
) -> PublishRequest:
    raw = snapshot_bytes(snapshot_obj)
    receipt_raw = receipt_bytes if receipt_bytes is not None else synthetic_receipt(snapshot_obj)
    stages_raw = stages_bytes if stages_bytes is not None else synthetic_stages(snapshot_obj)
    parsed_receipt = json.loads(receipt_raw.decode("utf-8"))
    approved_revisions = {
        str(event.wbo_event_id): parsed_receipt["reports"][str(event.wbo_event_id)].get(
            "revision",
            parsed_receipt["reports"][str(event.wbo_event_id)].get("raw", "0" * 64),
        )
        for event in snapshot_obj.events
        if str(event.wbo_event_id) in parsed_receipt.get("reports", {})
    }
    data = {
        "source": "wbo",
        "approved_by": "synthetic-operator",
        "approved_at": datetime(2026, 12, 26, 18, 0, tzinfo=UTC),
        "reuse_basis": "Fabricated for the local rehearsal.",
        "snapshot_sha256": sha256(raw).hexdigest(),
        "approved_event_ids": [event.local_id for event in snapshot_obj.events],
        "collector_receipt_sha256": sha256(receipt_raw).hexdigest(),
        "stage_registry_sha256": sha256(stages_raw).hexdigest(),
        "approved_revisions": approved_revisions,
    }
    data.update(approval_overrides)
    return PublishRequest(
        snapshot_bytes=raw,
        approval=ApprovalManifest(**data),
        collector_receipt_bytes=receipt_raw,
        stage_registry_bytes=stages_raw,
        allow_synthetic=allow_synthetic,
        expected_source="wbo",
        reviewed_candidates={
            str(event.wbo_event_id): synthetic_candidate(
                snapshot_obj,
                event,
                parsed_receipt["reports"][str(event.wbo_event_id)].get("holds", []),
            )
            for event in snapshot_obj.events
            if str(event.wbo_event_id) in parsed_receipt.get("reports", {})
        },
    )


def table_map(factory) -> dict[str, list]:
    with factory() as session:
        return {
            table.name: session.execute(select(table).order_by(*table.primary_key)).all()
            for table in Base.metadata.sorted_tables
        }


def _expect_error(fn, message: str):
    try:
        fn()
    except PublishError as exc:
        require(message in str(exc), f"Expected {message!r}, got {exc!r}")
        return
    raise RuntimeError(f"Expected PublishError matching {message!r}")


def rehearse_publish(socket):
    database = "publish"
    create_database(socket, database)
    alembic(socket, database, "upgrade", "head")
    alembic(socket, database, "check")
    factory = make_session_factory(database_env(socket, database)["DATABASE_URL"])
    wbo = synthetic_wbo()
    initial_parts = [f"{p.kind}:{p.external_id}" for p in wbo.parts]
    try:
        with connect(socket, database, OPERATOR) as operator:
            operator.execute((ROOT / "scripts/hosted_runtime_grants.sql").read_text())

        # 1. Preview rejects unapproved new catalog parts, accepts when explicitly approved.
        _expect_error(
            lambda: preview_publish(factory, make_request(wbo)),
            "Unapproved catalog changes",
        )
        initial_req = make_request(
            wbo,
            allow_catalog_changes=True,
            approved_new_parts=initial_parts,
            coverage_note="Synthetic rehearsal baseline.",
        )
        before_all = all_rows(factory)
        preview = preview_publish(factory, initial_req)
        require(before_all == all_rows(factory), "Preview mutated database state")
        require(
            preview["projected_totals"]
            == {
                "eligible_events": 1,
                "eligible_observations": 6,
                "broader_events": 2,
                "broader_observations": 7,
                "first_event_date": "2026-12-02",
                "last_event_date": "2026-12-02",
            },
            f"Unexpected projected totals: {preview['projected_totals']}",
        )

        # 2. Apply requires matching confirmation hash.
        _expect_error(
            lambda: apply_publish(factory, initial_req, confirm_sha256="0" * 64),
            "--confirm-sha256",
        )

        # 3. Initial apply succeeds and produces verification receipt.
        receipt1 = apply_publish(
            factory, initial_req, confirm_sha256=initial_req.approval.snapshot_sha256
        )
        require(receipt1["status"] == "verified" and not receipt1["replay"], "Initial apply failed")
        require(receipt1["citations_verified"] > 0, "No citations verified")

        # 4. Read-only verify matches applied receipt.
        verify_receipt = verify_publish(factory, initial_req)
        require(
            verify_receipt["totals"] == receipt1["totals"]
            and verify_receipt["refresh_id"] == receipt1["refresh_id"],
            "Verify receipt disagrees with apply receipt",
        )

        # 5. Immediate replay is idempotent and preserves original refresh timestamp.
        replay = apply_publish(
            factory, initial_req, confirm_sha256=initial_req.approval.snapshot_sha256
        )
        require(
            replay["replay"] is True
            and replay["published_at"] == receipt1["published_at"]
            and not any(replay["applied_counts"].values()),
            "Replay was not idempotent",
        )
        with factory() as session:
            require(
                session.scalar(select(func.count()).select_from(PublishedRefresh)) == 1,
                "Replay created duplicate published_refreshes rows",
            )

        # 6. Held reports, missing receipt entries, bad revisions, and stage mismatches rejected.
        _expect_error(
            lambda: preview_publish(factory, make_request(wbo, held_event_ids=["1"])),
            "Held event",
        )
        missing_receipt = encode_json({"status": "complete", "reports": {}})
        _expect_error(
            lambda: preview_publish(factory, make_request(wbo, receipt_bytes=missing_receipt)),
            "no entry",
        )
        held_receipt = synthetic_receipt(wbo, overrides={"1": {"holds": ["unverified_stage"]}})
        _expect_error(
            lambda: preview_publish(factory, make_request(wbo, receipt_bytes=held_receipt)),
            "Unresolved collector hold",
        )
        # Hold resolution with wrong revision is rejected.
        _expect_error(
            lambda: preview_publish(
                factory,
                make_request(
                    wbo,
                    receipt_bytes=held_receipt,
                    approved_hold_resolutions={
                        "1": {
                            "unverified_stage": HoldResolution(
                                revision="f" * 64,
                                justification="Verified both 3on3 stage controls on official page.",
                            )
                        }
                    },
                ),
            ),
            "Unresolved collector hold",
        )
        # Wrong stage registry title is rejected.
        bad_stages = json.loads(synthetic_stages(wbo))
        bad_stages["1"]["event_title"] = "Wrong Title"
        _expect_error(
            lambda: preview_publish(
                factory, make_request(wbo, stages_bytes=encode_json(bad_stages))
            ),
            "title does not match",
        )

        # 7. Duplicate WBO event ID with a different local_id is rejected.
        dup = wbo.model_copy(deep=True)
        dup.events = [dup.events[0].model_copy(deep=True)]
        dup.events[0].local_id = "999"
        _expect_error(
            lambda: preview_publish(factory, make_request(dup)),
            "WBO event ID conflict",
        )

        # 8. Reserved dates (UTC, local-tz boundary, extension, and collector lane) are excluded.
        for bad_time, bad_tz in (
            ("2026-12-18T12:00:00Z", "UTC"),
            ("2026-12-18T02:00:00Z", "America/Chicago"),
            ("2026-12-17T23:00:00Z", "Asia/Tokyo"),
            ("2027-01-01T12:00:00Z", "UTC"),
        ):
            reserved = wbo.model_copy(deep=True)
            reserved.events[0].occurred_at = datetime.fromisoformat(bad_time)
            reserved.events[0].timezone = bad_tz
            _expect_error(
                lambda s=reserved: preview_publish(factory, make_request(s)),
                "Reserved",
            )
        eval_receipt = synthetic_receipt(wbo, overrides={"1": {"lane": "evaluation"}})
        _expect_error(
            lambda: preview_publish(factory, make_request(wbo, receipt_bytes=eval_receipt)),
            "blocked",
        )

        # 9. Unapproved catalog metadata modification is rejected.
        mod_cat = wbo.model_copy(deep=True)
        mod_cat.parts[0].raw = {**mod_cat.parts[0].raw, "Lifecycle": "banned"}
        _expect_error(
            lambda: preview_publish(factory, make_request(mod_cat)),
            "Unapproved catalog changes",
        )

        # 10. Correction: row removal blocked without approval, failure recovers ALL non-audit rows.
        corrected = wbo.model_copy(deep=True)
        corrected.events[0].timezone = "America/New_York"
        corrected.events[0].observations.pop()
        _expect_error(
            lambda: preview_publish(factory, make_request(corrected)),
            "allow_removals",
        )

        before_fail = table_map(factory)

        def crash(_session):
            raise RuntimeError("Simulated mid-apply failure")

        corr_req = make_request(
            corrected,
            allow_removals=True,
            approved_removed_rows={"1": ["6"]},
            coverage_note="Synthetic correction applied.",
        )
        try:
            apply_publish(
                factory,
                corr_req,
                confirm_sha256=corr_req.approval.snapshot_sha256,
                after_write_hook=crash,
            )
        except RuntimeError as exc:
            require("Simulated mid-apply failure" in str(exc), "Unexpected failure")
        else:
            raise RuntimeError("Failure recovery check did not raise")

        after_fail = table_map(factory)
        for name in before_fail:
            if name == "import_runs":
                require(
                    len(after_fail[name]) == len(before_fail[name]) + 1,
                    "Expected exactly one failed ImportRun audit row",
                )
            else:
                require(
                    after_fail[name] == before_fail[name],
                    f"Failed apply mutated table {name}",
                )
        with factory() as session:
            require(
                session.scalar(
                    select(func.count()).select_from(ImportRun).where(ImportRun.status == "failed")
                )
                == 1,
                "Failed apply did not record failed ImportRun audit",
            )

        # 11. Apply approved correction, then verify stale replay of initial snapshot is REJECTED.
        corr_receipt = apply_publish(
            factory, corr_req, confirm_sha256=corr_req.approval.snapshot_sha256
        )
        require(
            corr_receipt["status"] == "verified"
            and corr_receipt["events_changed"] == 1
            and corr_receipt["totals"]["eligible_observations"] == 5
            and corr_receipt["totals"]["first_event_date"] == "2026-12-01",
            f"Unexpected correction receipt: {corr_receipt}",
        )
        after_corr = table_map(factory)
        _expect_error(
            lambda: apply_publish(
                factory, initial_req, confirm_sha256=initial_req.approval.snapshot_sha256
            ),
            "Stale replay",
        )
        after_stale = table_map(factory)
        for name in after_corr:
            if name != "import_runs":
                require(
                    after_stale[name] == after_corr[name],
                    f"Rejected stale replay mutated table {name}",
                )

        # 12. Validated hold resolution matching exact revision succeeds in preview.
        held_receipt = synthetic_receipt(
            corrected, overrides={"1": {"holds": ["unverified_stage"]}}
        )
        held_rev = json.loads(held_receipt)["reports"]["1"]["revision"]
        ok = preview_publish(
            factory,
            make_request(
                corrected,
                receipt_bytes=held_receipt,
                approved_hold_resolutions={
                    "1": {
                        "unverified_stage": HoldResolution(
                            revision=held_rev,
                            justification="Verified both 3on3 stage controls on official page.",
                        )
                    }
                },
            ),
        )
        require(ok["exclusions_verified"] is True, "Resolved hold preview failed")

        # 13. Runtime role reads published_refreshes and is denied writes.
        with (
            connect(socket, database, OPERATOR) as operator,
            connect(socket, database, RUNTIME) as runtime,
        ):
            owners = operator.execute("""
                SELECT relname, relkind, pg_get_userbyid(relowner) FROM pg_class
                WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'S')
            """).fetchall()
            verify_runtime_acl(runtime, owners)
            require(
                snapshot(runtime, SHARED)["published_refreshes"]
                == snapshot(operator, SHARED)["published_refreshes"],
                "Runtime published_refreshes differs from operator",
            )

        print("Verified preview, apply, citations, totals, corrections, replay, stale-replay")
        print("rejection, failure recovery, held/reserved/catalog/stage/identity guards, and ACLs.")
    finally:
        factory.kw["bind"].dispose()
