"""Tests for manual WBO publishing workflow and the hosted Sources page."""

import json
import sys
from dataclasses import replace
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.db import Alias, Event, ImportRun, PublishedRefresh, SourcePart
from app.domain.models import normalize
from app.hosted import create_hosted_app
from app.hosted_inventory import BackupRow, preview_rows
from app.imports.publish import (
    HoldResolution,
    PublishError,
    apply_publish,
    preview_publish,
    record_published_refresh,
    verify_publish,
)
from scripts import publish_wbo
from scripts.publish_wbo import _reserve_receipt_path
from scripts.rehearse_publish_wbo import (
    encode_json,
    make_request,
    synthetic_receipt,
    synthetic_stages,
    synthetic_wbo,
    table_map,
)


def _part_keys(wbo):
    return [f"{p.kind}:{p.external_id}" for p in wbo.parts]


def test_preview_apply_verify_and_replay(factory):
    wbo = synthetic_wbo()
    req = make_request(
        wbo,
        allow_catalog_changes=True,
        approved_new_parts=_part_keys(wbo),
        coverage_note="Synthetic baseline.",
    )

    preview = preview_publish(factory, req)
    assert preview["mode"] == "preview"
    assert preview["projected_totals"]["eligible_events"] == 1
    assert preview["projected_totals"]["broader_events"] == 2
    assert len(preview["catalog_changes"]["added"]) == len(wbo.parts)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0
        assert session.scalar(select(func.count()).select_from(ImportRun)) == 0
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 0

    with pytest.raises(PublishError, match="--confirm-sha256"):
        apply_publish(factory, req, confirm_sha256="0" * 64)

    receipt = apply_publish(factory, req, confirm_sha256=req.approval.snapshot_sha256)
    assert receipt["status"] == "verified"
    assert receipt["replay"] is False
    assert receipt["events_changed"] == 2
    assert receipt["citations_verified"] > 0

    verified = verify_publish(factory, req)
    assert verified["status"] == "verified"
    assert verified["totals"] == receipt["totals"]
    assert verified["refresh_id"] == receipt["refresh_id"]

    replay = apply_publish(factory, req, confirm_sha256=req.approval.snapshot_sha256)
    assert replay["replay"] is True
    assert replay["published_at"] == receipt["published_at"]
    assert not any(replay["applied_counts"].values())
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 1


def test_stale_replay_rejected_and_sources_stays_accurate(hosted_environment, factory):
    wbo = synthetic_wbo()
    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)

    corrected = wbo.model_copy(deep=True)
    corrected.events[0].observations.pop()
    corr_req = make_request(
        corrected,
        allow_removals=True,
        approved_removed_rows={"1": ["6"]},
        coverage_note="Removed row 6.",
    )
    corr_receipt = apply_publish(
        factory, corr_req, confirm_sha256=corr_req.approval.snapshot_sha256
    )
    assert corr_receipt["totals"]["eligible_observations"] == 5

    before_stale = table_map(factory)
    with pytest.raises(PublishError, match="Stale replay"):
        apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)
    after_stale = table_map(factory)
    for name in before_stale:
        if name != "import_runs":
            assert after_stale[name] == before_stale[name]

    app = create_hosted_app()
    with TestClient(app, base_url=hosted_environment) as client:
        app.state.database_engine = factory.kw["bind"]
        body = client.get("/sources").text
        assert "1 eligible 3on3 events (5 reported builds)" in body
        assert "https://worldbeyblade.org/terms/" in body
        assert "pages.php?page=terms-of-service" not in body


def test_manual_replay_rejects_overwriting_stage_provenance(factory):
    wbo = synthetic_wbo()
    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)

    updated = wbo.model_copy(deep=True)
    stages = json.loads(synthetic_stages(wbo))
    stages["1"].update(verified_on="2026-12-10", method="Re-verified from synthetic evidence")
    updated.events[0].raw = {
        **updated.events[0].raw,
        "_deck_scout_stage_verification": stages["1"],
    }
    with pytest.raises(PublishError, match="Stage verification metadata differs"):
        preview_publish(factory, make_request(updated))
    upd_req = make_request(updated, stages_bytes=encode_json(stages))
    upd_receipt = apply_publish(factory, upd_req, confirm_sha256=upd_req.approval.snapshot_sha256)
    assert upd_receipt["events_changed"] == 1
    change = upd_receipt["events"][0]["field_changes"]["raw"]
    assert change["from"]["_deck_scout_stage_verification"]["verified_on"] == "2026-12-02"

    with pytest.raises(PublishError, match="Stale replay"):
        apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)

    with factory() as session:
        stored_raw = session.scalar(select(Event.raw).where(Event.local_id == "1"))
        assert stored_raw["_deck_scout_stage_verification"] == {
            key: stages["1"][key] for key in ("verified_on", "method", "finals_stage_label")
        }


def test_failure_recovery_and_approved_corrections(factory):
    wbo = synthetic_wbo()
    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)

    corrected = wbo.model_copy(deep=True)
    corrected.events[0].timezone = "America/New_York"
    corrected.events[0].observations.pop()

    with pytest.raises(PublishError, match="allow_removals"):
        preview_publish(factory, make_request(corrected))

    before_fail = table_map(factory)

    def boom(_session):
        raise RuntimeError("injected failure")

    corr_req = make_request(corrected, allow_removals=True, approved_removed_rows={"1": ["6"]})
    with pytest.raises(RuntimeError, match="injected failure"):
        apply_publish(
            factory,
            corr_req,
            confirm_sha256=corr_req.approval.snapshot_sha256,
            after_write_hook=boom,
        )
    after_fail = table_map(factory)
    for name in before_fail:
        if name == "import_runs":
            assert len(after_fail[name]) == len(before_fail[name]) + 1
        else:
            assert after_fail[name] == before_fail[name]
    with factory() as session:
        assert (
            session.scalar(
                select(func.count()).select_from(ImportRun).where(ImportRun.status == "failed")
            )
            == 1
        )

    receipt = apply_publish(factory, corr_req, confirm_sha256=corr_req.approval.snapshot_sha256)
    assert receipt["events_changed"] == 1
    assert receipt["totals"]["eligible_observations"] == 5
    assert receipt["totals"]["first_event_date"] == "2026-12-01"
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 2


def test_catalog_changes_require_explicit_approval(factory):
    wbo = synthetic_wbo()
    with pytest.raises(PublishError, match="Unapproved catalog changes"):
        preview_publish(factory, make_request(wbo))

    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)

    modified = wbo.model_copy(deep=True)
    modified.parts[0].raw = {**modified.parts[0].raw, "Lifecycle": "banned"}
    with pytest.raises(PublishError, match="Unapproved catalog changes"):
        preview_publish(factory, make_request(modified))

    approved_mod = make_request(
        modified,
        allow_catalog_changes=True,
        approved_modified_parts=[f"{modified.parts[0].kind}:{modified.parts[0].external_id}"],
    )
    preview = preview_publish(factory, approved_mod)
    assert preview["catalog_changes"]["modified"] == [
        {
            "part": f"{modified.parts[0].kind}:{modified.parts[0].external_id}",
            "fields": ["metadata_json"],
        }
    ]
    apply_publish(factory, approved_mod, confirm_sha256=approved_mod.approval.snapshot_sha256)
    before_verify = table_map(factory)
    with pytest.raises(PublishError, match="Catalog metadata mismatch for blade:1"):
        verify_publish(factory, initial)
    assert verify_publish(factory, approved_mod)["status"] == "verified"
    assert table_map(factory) == before_verify


def test_verify_rejects_missing_typed_source_mapping(factory):
    wbo = synthetic_wbo()
    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)
    with factory.begin() as session:
        mapping = session.scalar(
            select(SourcePart).where(
                SourcePart.source == "wbo",
                SourcePart.kind == "blade",
                SourcePart.external_id == "1",
            )
        )
        session.delete(mapping)
    before_verify = table_map(factory)
    with pytest.raises(PublishError, match="Catalog mapping mismatch for blade:1"):
        verify_publish(factory, initial)
    assert table_map(factory) == before_verify


@pytest.mark.parametrize("name", ["Alias blade 1", "B-1"])
def test_verify_requires_typed_inventory_aliases(factory, name):
    wbo = synthetic_wbo()
    wbo.parts[0].abbreviation = "B-1"
    request = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, request, confirm_sha256=request.approval.snapshot_sha256)
    row = BackupRow(kind="blade", name=name, quantity=1)
    with factory.begin() as session:
        part_id = preview_rows(session, [row])[0]["part_id"]
        assert part_id is not None
        session.add(Alias(kind="blade", normalized_name="historical", part_id=part_id))
    assert verify_publish(factory, request)["status"] == "verified"

    with factory.begin() as session:
        alias = session.scalar(
            select(Alias).where(
                Alias.kind == "blade",
                Alias.part_id == part_id,
                Alias.normalized_name == normalize(name),
            )
        )
        session.delete(alias)
        assert preview_rows(session, [row])[0]["part_id"] is None
    before_verify = table_map(factory)
    with pytest.raises(PublishError, match="Catalog alias mismatch for blade:1"):
        verify_publish(factory, request)
    assert table_map(factory) == before_verify


def test_pinned_receipt_revisions_holds_stages_and_unique_wbo_id(factory):
    wbo = synthetic_wbo()
    base_req = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))

    # Omitted receipt and omitted stages rejected.
    with pytest.raises(PublishError, match="requires a pinned --collector-receipt"):
        preview_publish(
            factory,
            type(base_req)(
                **{**base_req.__dict__, "collector_receipt_bytes": None},
            ),
        )
    with pytest.raises(PublishError, match="requires a pinned --stages"):
        preview_publish(
            factory,
            type(base_req)(
                **{**base_req.__dict__, "stage_registry_bytes": None},
            ),
        )

    # Empty receipt missing event entry rejected.
    with pytest.raises(PublishError, match="no entry"):
        preview_publish(
            factory,
            make_request(
                wbo,
                receipt_bytes=encode_json({"status": "complete", "reports": {}}),
                allow_catalog_changes=True,
                approved_new_parts=_part_keys(wbo),
            ),
        )

    # Wrong approved revision rejected.
    with pytest.raises(PublishError, match="revision mismatch"):
        preview_publish(
            factory,
            make_request(
                wbo,
                approved_revisions={"1": "0" * 64, "2": "0" * 64},
                allow_catalog_changes=True,
                approved_new_parts=_part_keys(wbo),
            ),
        )

    # Unresolved hold and wrong-revision hold resolution rejected.
    held = synthetic_receipt(wbo, overrides={"1": {"holds": ["unverified_stage"]}})
    held_rev = json.loads(held)["reports"]["1"]["revision"]
    with pytest.raises(PublishError, match="Unresolved collector hold"):
        preview_publish(
            factory,
            make_request(
                wbo,
                receipt_bytes=held,
                allow_catalog_changes=True,
                approved_new_parts=_part_keys(wbo),
            ),
        )
    with pytest.raises(PublishError, match="Unresolved collector hold"):
        preview_publish(
            factory,
            make_request(
                wbo,
                receipt_bytes=held,
                approved_hold_resolutions={
                    "1": {
                        "unverified_stage": HoldResolution(
                            revision="f" * 64,
                            justification="Verified both 3on3 stage controls on official page.",
                        )
                    }
                },
                allow_catalog_changes=True,
                approved_new_parts=_part_keys(wbo),
            ),
        )

    # Matching revision hold resolution passes.
    ok = preview_publish(
        factory,
        make_request(
            wbo,
            receipt_bytes=held,
            approved_hold_resolutions={
                "1": {
                    "unverified_stage": HoldResolution(
                        revision=held_rev,
                        justification="Verified both 3on3 stage controls on official page.",
                    )
                }
            },
            allow_catalog_changes=True,
            approved_new_parts=_part_keys(wbo),
        ),
    )
    assert ok["exclusions_verified"] is True

    # Stage title, URL, and battle-type mismatch rejected.
    for field, value, message in (
        ("event_title", "Different Title", "title does not match"),
        ("event_url", "https://worldbeyblade.org/fixture/other", "URL does not match"),
        ("finals_battle_type", 2, "battle types do not match"),
    ):
        stages = json.loads(synthetic_stages(wbo))
        stages["1"][field] = value
        if field == "finals_battle_type":
            stages["1"]["finals_stage_label"] = "Counter · synthetic finals"
        with pytest.raises(PublishError, match=message):
            preview_publish(
                factory,
                make_request(
                    wbo,
                    stages_bytes=encode_json(stages),
                    allow_catalog_changes=True,
                    approved_new_parts=_part_keys(wbo),
                ),
            )

    # Duplicate WBO event ID under different local_id rejected.
    apply_publish(factory, base_req, confirm_sha256=base_req.approval.snapshot_sha256)
    dup = wbo.model_copy(deep=True)
    dup.events = [dup.events[0].model_copy(deep=True)]
    dup.events[0].local_id = "999"
    with pytest.raises(PublishError, match="WBO event ID conflict"):
        preview_publish(factory, make_request(dup))


def test_new_wbo_id_cannot_replace_an_existing_local_event(factory):
    wbo = synthetic_wbo()
    initial = make_request(wbo, allow_catalog_changes=True, approved_new_parts=_part_keys(wbo))
    apply_publish(factory, initial, confirm_sha256=initial.approval.snapshot_sha256)
    before = table_map(factory)

    # The new tournament reuses the local ID and all observation IDs.
    replacement = wbo.events[0]
    replacement.wbo_event_id = 99
    replacement.title = "Different synthetic tournament"
    replacement.observations[0].placement = 99
    wbo.events = [replacement]
    request = make_request(wbo)
    with pytest.raises(PublishError, match="WBO event ID conflict"):
        preview_publish(factory, request)
    with pytest.raises(PublishError, match="WBO event ID conflict"):
        apply_publish(factory, request, confirm_sha256=request.approval.snapshot_sha256)
    after = table_map(factory)
    for name in before:
        if name != "import_runs":
            assert after[name] == before[name]
    assert verify_publish(factory, initial)["status"] == "verified"


@pytest.mark.parametrize(
    ("occurred_at", "timezone"),
    [
        ("2026-12-18T12:00:00Z", "UTC"),
        ("2026-12-18T02:00:00Z", "America/Chicago"),
        ("2026-12-17T23:00:00Z", "Asia/Tokyo"),
        ("2027-01-01T12:00:00Z", "UTC"),
    ],
)
def test_excludes_reserved_and_extension_dates(factory, occurred_at, timezone):
    wbo = synthetic_wbo()
    wbo.events[0].occurred_at = datetime.fromisoformat(occurred_at)
    wbo.events[0].timezone = timezone
    with pytest.raises(PublishError, match="Reserved"):
        preview_publish(factory, make_request(wbo))


def test_approved_revision_cannot_cover_changed_placement(factory):
    wbo = synthetic_wbo()
    reviewed = make_request(wbo)
    wbo.events[0].observations[0].placement = 999
    changed = make_request(wbo, receipt_bytes=reviewed.collector_receipt_bytes)
    with pytest.raises(PublishError, match="candidate revision mismatch"):
        preview_publish(factory, changed)


def test_approved_revision_cannot_substitute_a_different_blade(factory):
    wbo = synthetic_wbo()
    reviewed = make_request(wbo)
    wbo.parts[0].name = "Different synthetic blade"
    changed = make_request(wbo, receipt_bytes=reviewed.collector_receipt_bytes)
    with pytest.raises(PublishError, match="Snapshot parts differ"):
        preview_publish(factory, replace(changed, reviewed_candidates=reviewed.reviewed_candidates))


def test_receipt_path_reserved_exclusively(tmp_path):
    existing = tmp_path / "existing.json"
    existing.write_text("{}")
    with pytest.raises(FileExistsError):
        _reserve_receipt_path(existing, [])
    with pytest.raises(SystemExit):
        _reserve_receipt_path(existing, [existing])
    fresh = tmp_path / "receipt.json"
    handle = _reserve_receipt_path(fresh, [existing])
    handle.close()
    assert fresh.exists()


def test_committed_receipt_survives_broken_stdout(tmp_path, monkeypatch, factory):
    request = make_request(synthetic_wbo())
    inputs = [
        request.snapshot_bytes,
        request.approval.model_dump_json().encode(),
        request.collector_receipt_bytes,
        request.stage_registry_bytes,
    ]
    paths = [tmp_path / f"input-{index}.json" for index in range(len(inputs))]
    for path, data in zip(paths, inputs, strict=True):
        path.write_bytes(data)
    receipt = tmp_path / "receipt.json"
    for key, candidate in request.reviewed_candidates.items():
        revision = request.approval.approved_revisions[key]
        path = tmp_path / "historical" / key / f"{revision}.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(encode_json(candidate))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "publish_wbo",
            str(paths[0]),
            "--approval",
            str(paths[1]),
            "--collector-receipt",
            str(paths[2]),
            "--review-dir",
            str(tmp_path),
            "--stages",
            str(paths[3]),
            "--apply",
            "--confirm-sha256",
            request.approval.snapshot_sha256,
            "--receipt",
            str(receipt),
        ],
    )
    monkeypatch.setattr(publish_wbo, "open_neon_operator", lambda _: factory)
    monkeypatch.setattr(publish_wbo, "apply_publish", lambda *args, **kwargs: {"run_id": 1})

    def broken_pipe(*args, **kwargs):
        raise BrokenPipeError

    monkeypatch.setattr(publish_wbo, "print", broken_pipe, raising=False)
    with pytest.raises(BrokenPipeError):
        publish_wbo.main()
    assert json.loads(receipt.read_text()) == {"run_id": 1}


def test_sources_page_reports_refresh_status_and_gaps(hosted_environment, factory, monkeypatch):
    app = create_hosted_app()
    engine = factory.kw["bind"]

    with TestClient(app, base_url=hosted_environment) as client:
        app.state.database_engine = engine
        pending = client.get("/sources")
        assert pending.status_code == 200
        assert "not yet published" in pending.text
        assert "local discovery only" in pending.text
        assert "December 18–31, 2026" in pending.text
        assert "https://worldbeyblade.org/terms/" in pending.text

        with factory.begin() as session:
            refresh, created = record_published_refresh(
                session,
                source="wbo",
                snapshot_sha256="a" * 64,
                coverage_note="Synthetic published status check.",
            )
            assert created is True
            same, created_again = record_published_refresh(
                session, source="wbo", snapshot_sha256="a" * 64
            )
            assert created_again is False and same.id == refresh.id

        published = client.get("/sources")
        assert published.status_code == 200
        assert "UTC" in published.text
        assert "(wbo)" in published.text
        assert "Synthetic published status check." in published.text
        assert "local discovery only" in published.text

        def fail_scalar(*args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

        monkeypatch.setattr("app.hosted.Session.scalar", fail_scalar)
        unavailable = client.get("/sources")
        assert unavailable.status_code == 200
        assert "temporarily unavailable" in unavailable.text
