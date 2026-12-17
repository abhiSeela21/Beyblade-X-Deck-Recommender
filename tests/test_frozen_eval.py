"""Fabricated future reports in isolated temp roots; never consume the real receipt."""

import json
import subprocess
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.frozen_eval import cli, freeze, pipeline
from app.frozen_eval.contracts import Batch, validate_batch
from app.frozen_eval.report import measure, summarize

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2027, 1, 2, tzinfo=UTC)


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


def sample_snapshot():
    catalog = [
        [g * 3 + i + 1, kind, f"Synthetic {kind} {i}", "conventional", "", None, True]
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(3)
    ]
    catalog += [
        [10 + i, "blade", f"Synthetic integrated {i}", "integrated", "", None, True]
        for i in range(3)
    ]
    return {
        "frozen_at_utc": "2026-12-17T00:07:23.006479+00:00",
        "events": [
            {
                "identity": "wbo:1",
                "date": "2026-12-01T12:00:00+00:00",
                "url": "https://worldbeyblade.org/tournaments/synthetic-training",
            }
        ],
        "catalog": catalog,
        "profiles": ["synthetic"],
        "rankers": {"fixed_blend": {"k": 3}},
        "search": freeze.SEARCH,
        "eligible_training_entries": [
            {"parts": [i + 1, i + 4, i + 7], "events": ["wbo:1"]} for i in range(3)
        ],
    }


def sample_batch(frozen):
    by_id = {r[0]: r for r in frozen["catalog"]}
    builds = [
        {
            "raw_text": "FABRICATED TEST-ONLY build",
            "configuration": "conventional",
            "components": [
                {
                    "role": by_id[pid][1],
                    "source_name": by_id[pid][2],
                    "normalized_name": by_id[pid][2],
                    "frozen_part_id": pid,
                }
                for pid in (i + 1, i + 4, i + 7)
            ],
        }
        for i in range(3)
    ]
    events = []
    for i in range(10):
        url = f"https://worldbeyblade.org/tournaments/fabricated-test-{i}"
        events.append(
            {
                "identity": f"wbo:test-{i}",
                "canonical_url": url,
                "event_date": f"2026-12-{18 + i}",
                "date_basis": "actual_event_date",
                "date_precision": "date",
                "date_source_url": url,
                "organizer_id": f"synthetic-organizer-{i % 5}",
                "organizer_source_url": url,
                "division_or_edition": "synthetic main",
                "report_scope": "winner_only",
                "deduplication_note": "Fabricated isolated test fixture, not real evidence.",
                "stages": [
                    {
                        "id": "finals",
                        "format": "3on3",
                        "evidence_url": url,
                        "uncertainty": "Fabricated test rules; not a real tournament.",
                    }
                ],
                "decks": [
                    {
                        "source_row_id": "winner",
                        "player_id": "player-1",
                        "placement": 1,
                        "stage_ids": ["finals"],
                        "kind": "registered_deck",
                        "source_url": url,
                        "builds": deepcopy(builds),
                    }
                ],
            }
        )
    return {
        "schema_version": 1,
        "batch_id": "synthetic-test-only",
        "synthetic": False,
        "window_start": "2026-12-18",
        "window_end": "2026-12-31",
        "collection_completed_at": "2027-01-01T12:00:00Z",
        "complete_window": True,
        "selection_method": "Fabricated isolated tests; no external reports were retrieved.",
        "coverage_limitations": "Entirely synthetic data for testing, never independent evidence.",
        "all_qualifying_events_included": True,
        "events": events,
        "discovery_log": [
            {
                "identity": e["identity"],
                "source_url": e["canonical_url"],
                "disposition": "included",
                "reason": "Fabricated fixture",
            }
            for e in events
        ],
    }


def parse(value):
    return Batch.model_validate_json(json.dumps(value))


def test_batch_deduplicates_event_support_and_keeps_unsupported_event_denominator():
    frozen = sample_snapshot()
    raw = sample_batch(frozen)
    duplicate = deepcopy(raw["events"][0]["decks"][0])
    duplicate.update(source_row_id="runner-up", player_id="player-2", placement=2)
    raw["events"][0]["decks"].append(duplicate)
    result = validate_batch(parse(raw), frozen, now=NOW)
    assert result["counts"]["eligible_build_observations"] == 33
    assert sum(len(row["events"]) for row in result["eligible"]) == 30
    last = raw["events"][-1]["decks"][0]["builds"]
    for i, build in enumerate(last):
        build["configuration"] = "integrated_blade"
        build["components"] = [
            {
                "role": "blade",
                "source_name": f"Synthetic integrated {i}",
                "normalized_name": f"Synthetic integrated {i}",
                "frozen_part_id": 10 + i,
            },
            build["components"][-1],
        ]
    result = validate_batch(parse(raw), frozen, now=NOW)
    assert result["counts"]["unsupported_build_observations"] == 3
    assert len(result["event_organizers"]) == 10
    assert sum(len(row["events"]) for row in result["eligible"]) == 27
    prediction = {"lineups": [{"combos": [{"part_ids": [i + 1, i + 4, i + 7]} for i in range(3)]}]}
    assert measure(prediction, result)["event_hit_rate"] == 0.9


@pytest.mark.parametrize(
    "case",
    [
        "synthetic",
        "future",
        "window",
        "training",
        "missing-log",
        "pending",
        "organizers",
        "short-batch",
        "duplicate-player",
        "publication",
        "fake-ratchet",
        "untyped-id",
        "name-mismatch",
        "flatten-integrated",
        "placeholder",
        "false-attestation",
        "duplicate-part",
    ],
)
def test_contract_rejects_invalid_collection(case):
    frozen = sample_snapshot()
    raw = sample_batch(frozen)
    event = raw["events"][0]
    build = event["decks"][0]["builds"][0]
    now = NOW
    if case == "synthetic":
        raw["synthetic"] = True
    elif case == "future":
        now = datetime(2026, 12, 17, tzinfo=UTC)
    elif case == "window":
        raw["window_end"] = "2027-01-01"
    elif case == "training":
        event["identity"] = "wbo:1"
    elif case == "missing-log":
        raw["discovery_log"].pop()
    elif case == "pending":
        raw["discovery_log"][-1]["disposition"] = "pending"
    elif case == "organizers":
        for e in raw["events"]:
            e["organizer_id"] = "one-organizer"
    elif case == "short-batch":
        raw["events"].pop()
        raw["discovery_log"].pop()
    elif case == "duplicate-player":
        event["decks"].append(deepcopy(event["decks"][0]))
    elif case == "publication":
        event["date_basis"] = "publication_date"
    elif case == "fake-ratchet":
        build["configuration"] = "integrated_blade"
    elif case == "untyped-id":
        build["components"][0]["frozen_part_id"] = 4
    elif case == "name-mismatch":
        build["components"][0]["normalized_name"] = "Guessed alias"
    elif case == "flatten-integrated":
        build["components"][0].update(frozen_part_id=10, normalized_name="Synthetic integrated 0")
    elif case == "placeholder":
        event["occurred_at"] = "2026-12-18T12:00:00Z"
    elif case == "false-attestation":
        raw["complete_window"] = 1
    elif case == "duplicate-part":
        event["decks"][0]["builds"][1] = deepcopy(build)
    with pytest.raises(ValueError):
        validate_batch(parse(raw), frozen, now=now)


def test_unknown_parts_and_stage_union_exclusions_are_visible():
    frozen = sample_snapshot()
    raw = sample_batch(frozen)
    raw["events"][0]["decks"][0]["builds"][0]["components"][0].update(
        frozen_part_id=None, normalized_name=None, source_name="New out-of-catalog part"
    )
    event = raw["events"][1]
    extra = deepcopy(event["decks"][0])
    extra.update(source_row_id="union", player_id="player-2", kind="union_of_matches")
    event["decks"].append(extra)
    result = validate_batch(parse(raw), frozen, now=NOW)
    assert result["counts"]["unsupported_build_observations"] == 1
    assert result["counts"]["excluded_stage_or_union_builds"] == 3
    assert len(result["exclusions"]) == 4


def test_extension_is_complete_and_necessary():
    frozen = sample_snapshot()
    raw = sample_batch(frozen)
    raw.update(window_end="2027-01-07", collection_completed_at="2027-01-08T12:00:00Z")
    now = datetime(2027, 1, 9, tzinfo=UTC)
    with pytest.raises(ValueError, match="earliest"):
        validate_batch(parse(raw), frozen, now=now)
    raw["events"][-1]["event_date"] = "2027-01-02"
    checked = validate_batch(parse(raw), frozen, now=now)
    assert checked["counts"]["eligible_build_observations"] == 30


def test_incomplete_modular_build_is_not_a_complete_report():
    frozen = sample_snapshot()
    frozen["catalog"] += [
        [13, "blade", "Synthetic CX", "modular", "", None, True],
        [14, "lockChip", "Synthetic chip", "modular", "", None, True],
        [15, "assistBlade", "Synthetic assist", "modular", "", None, True],
    ]
    raw = sample_batch(frozen)
    build = raw["events"][0]["decks"][0]["builds"][0]
    build["configuration"] = "cx"
    build["components"] = [
        {"role": role, "source_name": name, "normalized_name": name, "frozen_part_id": pid}
        for pid, role, name in [
            (13, "blade", "Synthetic CX"),
            (14, "lockChip", "Synthetic chip"),
            (15, "assistBlade", "Synthetic assist"),
            (7, "bit", "Synthetic bit 0"),
        ]
    ]
    with pytest.raises(ValueError, match="mapped combined bit"):
        validate_batch(parse(raw), frozen, now=NOW)
    build["configuration"] = "unknown"
    checked = validate_batch(parse(raw), frozen, now=NOW)
    assert checked["counts"]["unsupported_build_observations"] == 1


@pytest.fixture(scope="module")
def original_blobs():
    snapshot = json.loads((ROOT / freeze.SNAPSHOT).read_bytes())
    blobs = {
        f"app/domain/{name}.py": freeze.git_blob(ROOT, f"app/domain/{name}.py")
        for name in freeze.MODULES
    }
    assert all(
        freeze.sha256(data) == snapshot["code_and_registry_sha256"][path]
        for path, data in blobs.items()
    )
    return blobs


@pytest.fixture
def isolated_freeze(tmp_path, monkeypatch, original_blobs):
    frozen = sample_snapshot()
    profiles = json.dumps({"synthetic": {str(i): 1 for i in range(1, 10)}}).encode()
    frozen["code_and_registry_sha256"] = {p: freeze.sha256(b) for p, b in original_blobs.items()}
    frozen["local_private_artifact_sha256"] = {freeze.INVENTORIES: freeze.sha256(profiles)}
    raw = json.dumps(frozen).encode()
    for name, data in {
        freeze.SNAPSHOT: raw,
        freeze.INVENTORIES: profiles,
        **original_blobs,
    }.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    lock = (ROOT / "uv.lock").read_bytes()
    (tmp_path / "uv.lock").write_bytes(lock)
    monkeypatch.setattr(freeze, "SNAPSHOT_SHA256", freeze.sha256(raw))
    monkeypatch.setattr(pipeline, "SNAPSHOT_SHA256", freeze.sha256(raw))
    monkeypatch.setattr(
        freeze, "git_blob", lambda root, path: lock if path == "uv.lock" else original_blobs[path]
    )
    monkeypatch.setattr(pipeline, "datetime", FixedClock)
    batch = tmp_path / "data/local/synthetic-batch.json"
    batch.write_text(json.dumps(sample_batch(frozen)))
    return tmp_path, frozen, batch


def test_frozen_worker_isolated_predictions_match_manual_fixture(isolated_freeze):
    root, frozen, _ = isolated_freeze
    verified = freeze.verify_freeze(root)
    with freeze.frozen_runtime(verified["blobs"]) as runtime:
        result = freeze.run_worker(
            runtime,
            {"task": "predictions", "snapshot": frozen, "inventories": verified["inventories"]},
        )
    methods = result["profiles"]["synthetic"]["methods"]
    assert set(methods) == {"current_exact", "blade_bit", "fixed_blend"}
    for prediction in methods.values():
        assert prediction["status"] == "ok"
        assert {tuple(c["part_ids"]) for c in prediction["lineups"][0]["combos"]} == {
            (1, 4, 7),
            (2, 5, 8),
            (3, 6, 9),
        }


@pytest.mark.parametrize("reports", [2, 3])
def test_broad_frozen_failures_and_offline_certificate_are_separate(isolated_freeze, reports):
    root, frozen, _ = isolated_freeze
    verified = freeze.verify_freeze(root)
    frozen = deepcopy(frozen)
    frozen["catalog"] = [
        [g * 18 + i + 1, kind, f"Synthetic {kind} {i:02}", "conventional", "", None, True]
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(18)
    ]
    frozen["eligible_training_entries"] = [
        {"parts": [i + 1, i + 19, i + 37], "events": ["wbo:1"]} for i in range(reports)
    ]
    with freeze.frozen_runtime(verified["blobs"]) as runtime:
        result = freeze.run_worker(
            runtime,
            {
                "task": "predictions",
                "snapshot": frozen,
                "inventories": {"synthetic": {str(i): 1 for i in range(1, 55)}},
            },
        )
    profile = result["profiles"]["synthetic"]
    assert profile["methods"]["current_exact"]["status"] == "search_limit"
    assert not profile["methods"]["current_exact"]["lineups"]
    assert profile["methods"]["blade_bit"]["status"] == "search_limit"
    if reports == 3:
        assert profile["methods"]["fixed_blend"]["status"] == "ok"
        assert (
            profile["current_exact_offline_diagnostic"]["mode"]
            == "certified_offline_reported_objective"
        )
    else:
        assert profile["methods"]["fixed_blend"]["status"] == "insufficient_evidence"
        assert profile["current_exact_offline_diagnostic"] is None


def test_original_bytes_run_even_when_current_tree_differs(isolated_freeze):
    root, _, _ = isolated_freeze
    (root / "app/domain/ranking.py").write_text(
        "raise RuntimeError('Must not execute current code')"
    )
    verified = freeze.verify_freeze(root)
    assert verified["provenance"]["working_tree_matches"]["app/domain/ranking.py"] is False
    with freeze.frozen_runtime(verified["blobs"]) as runtime:
        result = freeze.run_worker(
            runtime,
            {
                "task": "predictions",
                "snapshot": verified["snapshot"],
                "inventories": verified["inventories"],
            },
        )
    assert result["profiles"]["synthetic"]["methods"]["current_exact"]["status"] == "ok"


def test_pipeline_once_only_and_metric_reproduction(isolated_freeze, monkeypatch):
    root, _, batch = isolated_freeze
    report = root / "data/local/test-report.json"
    actual = pipeline.run_worker
    tasks = []

    def guarded(runtime, payload):
        tasks.append(payload["task"])
        if payload["task"] == "predictions":
            assert "heldout" not in payload and "batch" not in payload
        return actual(runtime, payload)

    monkeypatch.setattr(pipeline, "run_worker", guarded)
    result = pipeline.evaluate(root, batch, report)
    assert result["status"] == "completed"
    assert tasks == ["predictions", "hindsight"]
    saved = json.loads(report.read_bytes())
    metrics = saved["summary"]["profiles"]["synthetic"]["methods"]["current_exact"]["metrics"]
    assert metrics["matched_combos"] == 3
    assert metrics["combo_event_support"] == 30
    assert metrics["event_hit_rate"] == 1
    assert saved["summary"]["organizer_coverage"]["organizers"] == 5
    assert pipeline.verify_report(root, report)["rankers_run"] is False
    assert tasks == ["predictions", "hindsight"]
    with pytest.raises(FileExistsError):
        pipeline.evaluate(root, batch, root / "data/local/second.json")
    assert len(tasks) == 2
    with pytest.raises(ValueError, match="new output"):
        pipeline.evaluate(root, batch, report)


def test_failed_attempt_remains_reserved(isolated_freeze, monkeypatch):
    root, _, batch = isolated_freeze

    def fail(*args):
        raise RuntimeError("Synthetic worker failure")

    monkeypatch.setattr(pipeline, "run_worker", fail)
    output = root / "data/local/failed.json"
    with pytest.raises(RuntimeError):
        pipeline.evaluate(root, batch, output)
    assert not output.exists()
    assert json.loads(pipeline.receipt_path(root).read_bytes())["status"] == "failed_or_interrupted"
    with pytest.raises(FileExistsError):
        pipeline.evaluate(root, batch, output)


@pytest.mark.parametrize("target", ["snapshot", "profile", "lock", "report", "batch"])
def test_modified_inputs_and_results_fail_closed(isolated_freeze, target):
    root, _, batch = isolated_freeze
    report = root / "data/local/report.json"
    if target in {"batch", "report"}:
        pipeline.evaluate(root, batch, report)
        path = batch if target == "batch" else report
        path.write_bytes(path.read_bytes() + b" ")
        with pytest.raises(ValueError):
            pipeline.verify_report(root, report)
    else:
        path = (
            root
            / {"snapshot": freeze.SNAPSHOT, "profile": freeze.INVENTORIES, "lock": "uv.lock"}[
                target
            ]
        )
        path.write_bytes(path.read_bytes() + b" ")
        with pytest.raises(ValueError):
            freeze.verify_freeze(root)


def test_private_path_escape_and_schema_command(tmp_path, capsys):
    with pytest.raises(ValueError):
        pipeline.local_path(tmp_path, tmp_path / "tracked.json")
    assert cli.main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out)["additionalProperties"] is False


def test_search_failure_is_missing_metrics_not_a_zero_score():
    validated = validate_batch(parse(sample_batch(sample_snapshot())), sample_snapshot(), now=NOW)
    fail = {
        "status": "search_limit",
        "lineups": [],
        "message": "Synthetic limit",
        "mode": "frozen_search",
    }
    predictions = {
        "profiles": {
            "synthetic": {
                "methods": {"current_exact": fail, "blade_bit": fail, "fixed_blend": fail},
                "current_exact_offline_diagnostic": None,
            }
        }
    }
    hindsight = {"profiles": {"synthetic": {"all_builds": fail, "training_reported_builds": fail}}}
    summary = summarize(predictions, hindsight, validated)
    assert len(summary["search_failures"]) == 5
    assert all(
        value["metrics"] is None for value in summary["profiles"]["synthetic"]["methods"].values()
    )
    assert all(
        value is None
        for value in summary["profiles"]["synthetic"]["paired_event_support_differences"].values()
    )


def test_worker_timeout_and_missing_history_fail_cleanly(tmp_path, monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("synthetic", 180)

    monkeypatch.setattr(freeze.subprocess, "run", timeout)
    with pytest.raises(RuntimeError, match="no automatic retry"):
        freeze.run_worker(tmp_path, {})

    def absent(*args, **kwargs):
        raise subprocess.CalledProcessError(128, "synthetic")

    monkeypatch.setattr(freeze.subprocess, "check_output", absent)
    with pytest.raises(ValueError, match="history is unavailable"):
        freeze.git_blob(tmp_path, "app/domain/ranking.py")


def test_cli_validation_errors_do_not_echo_private_records(isolated_freeze, monkeypatch, capsys):
    root, _, batch = isolated_freeze
    raw = json.loads(batch.read_bytes())
    raw["unexpected_private_field"] = "PRIVATE_TEST_SENTINEL"
    batch.write_text(json.dumps(raw))
    monkeypatch.setattr(cli, "__file__", str(root / "app/frozen_eval/cli.py"))
    assert cli.main(["validate", "--batch", str(batch)]) == 1
    captured = capsys.readouterr()
    assert "PRIVATE_TEST_SENTINEL" not in captured.err
    assert json.loads(captured.err)["status"] == "error"
