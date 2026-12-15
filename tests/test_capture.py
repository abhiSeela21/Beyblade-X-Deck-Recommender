import json
from types import SimpleNamespace

import pytest

from app.wbo.capture import capture_page
from app.wbo.client import Catalog, TournamentPage, WboNotFound, WinningCombos
from app.wbo.mapping import configuration, snapshot_from_capture


def fake_api(*, fail=False):
    catalog = Catalog.model_validate(
        {
            "Blades": [
                {
                    "ID": 1,
                    "Name": "SyntheticBlade",
                    "RatchetIntegrated": False,
                    "System": "BX",
                    "Aliases": ["Synthetic Blade"],
                }
            ],
            "Ratchets": [{"ID": 1, "Name": "Test ratchet", "Simple": False}],
            "Bits": [{"ID": 1, "Name": "Test bit", "Combined": False}],
            "LockChips": [{"ID": 1, "Name": "Test chip"}],
        }
    )
    page = TournamentPage.model_validate(
        {
            "Tournaments": [
                {
                    "ID": 7,
                    "WBOEventID": 700,
                    "Title": "Synthetic event",
                    "Format": 10,
                    "EventTime": "2026-12-01T12:00:00Z",
                    "MyBBLink": "https://worldbeyblade.org/Thread-synthetic-fixture",
                }
            ],
            "Page": 1,
            "TotalPages": 1,
            "TotalItems": 1,
            "ItemsPerPage": 5,
        }
    )
    report = WinningCombos.model_validate(
        {
            "EventID": 700,
            "TournamentTitle": "Synthetic event",
            "Combos": [
                {
                    "ID": 77,
                    "First": True,
                    "Finals": False,
                    "Placement": 1,
                    "Blade": {"ID": 1, "Name": "SyntheticBlade"},
                    "Ratchet": {"ID": 1, "Name": "Test ratchet"},
                    "Bit": {"ID": 1, "Name": "Test bit"},
                    "PlayerID": 123,
                    "PlayerName": "Synthetic player",
                    "LockChip": None,
                }
            ],
        }
    )

    def combos(**kwargs):
        assert kwargs["wbo_event_id"] == 700
        if fail:
            raise WboNotFound("Synthetic 404")
        return report

    return SimpleNamespace(
        catalog=lambda: catalog,
        tournaments=lambda **_: page,
        winning_combos=combos,
    )


def test_private_capture_sanitizes_players_and_maps_without_guessing_stages(tmp_path):
    folder = capture_page(tmp_path, client=fake_api())
    raw = json.loads((folder / "combos-700.json").read_text())
    assert "PlayerName" not in raw["Combos"][0]
    assert "PlayerID" not in raw["Combos"][0]
    snapshot = snapshot_from_capture(folder, reuse_basis="Synthetic mapping test only.")
    assert len(snapshot.parts) == 4
    assert snapshot.events[0].local_id == "7"
    assert snapshot.events[0].wbo_event_id == 700
    assert snapshot.events[0].first_battle_type is None
    assert snapshot.events[0].combo_status == "available"
    assert snapshot.parts[0].aliases == ["Synthetic Blade"]


def test_failed_report_remains_upstream_failure_not_absent(tmp_path):
    folder = capture_page(tmp_path, client=fake_api(fail=True))
    snapshot = snapshot_from_capture(folder, reuse_basis="Synthetic mapping test only.")
    assert snapshot.events[0].combo_status == "upstream_failure"
    assert not snapshot.events[0].observations


def test_source_verified_stage_mapping_required_for_eligible_evidence(tmp_path):
    folder = capture_page(tmp_path, client=fake_api())
    verified = {
        "event_title": "Synthetic event",
        "event_url": "https://worldbeyblade.org/Thread-synthetic-fixture",
        "first_battle_type": 1,
        "first_stage_label": "3on3 · 4-point · Swiss",
        "source_url": "https://worldbeyblade.org/Thread-test",
        "verified_on": "2026-12-13",
        "method": "Synthetic stage verification in isolated tests.",
    }
    snapshot = snapshot_from_capture(
        folder,
        reuse_basis="Synthetic mapping test only.",
        stages={
            "700": verified,
        },
    )
    assert snapshot.events[0].first_battle_type == 1
    assert snapshot.events[0].raw["_deck_scout_stage_verification"]["verified_on"] == "2026-12-13"
    with pytest.raises(ValueError, match="source_url"):
        snapshot_from_capture(
            folder,
            reuse_basis="Synthetic mapping test only.",
            stages={
                "700": {k: v for k, v in verified.items() if k != "source_url"},
            },
        )


@pytest.mark.parametrize(
    ("kind", "raw", "expected"),
    [
        ("blade", {"RatchetIntegrated": True}, "integrated"),
        ("blade", {"RatchetIntegrated": False, "System": "CXE"}, "modular"),
        ("blade", {"RatchetIntegrated": False, "SimpleRatchetsOnly": True}, "unknown"),
        ("bit", {"Combined": True}, "combined"),
        ("bit", {}, "unknown"),
        ("ratchet", {"Simple": True}, "unknown"),
    ],
)
def test_compatibility_metadata_is_not_silently_discarded(kind, raw, expected):
    assert configuration(kind, raw) == expected


@pytest.mark.parametrize(
    "parameters",
    [
        {"page": 0},
        {"per_page": 51},
        {"combo_limit": 0},
        {"search": " "},
        {"search": "x" * 101},
    ],
)
def test_invalid_capture_parameters_make_no_network_request(tmp_path, parameters):
    def unexpected_request():
        raise AssertionError("Invalid parameters must not make a request.")

    with pytest.raises(ValueError):
        capture_page(tmp_path, client=SimpleNamespace(catalog=unexpected_request), **parameters)


def test_scoped_capture_uses_documented_search_and_x_format(tmp_path):
    api = fake_api()
    original = api.tournaments

    def tournaments(**parameters):
        assert parameters["search"] == "Synthetic event"
        assert parameters["format_code"] == 10
        return original(**parameters)

    api.tournaments = tournaments
    folder = capture_page(tmp_path, search="Synthetic event", client=api)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["search"] == "Synthetic event"
    assert manifest["format"] == 10


def test_legacy_capture_import_preserves_raw_link_and_verified_provenance(tmp_path, factory):
    from app.imports.snapshot import import_snapshot
    from app.repository import load_evidence

    api = fake_api()
    page = api.tournaments()
    page.tournaments[0].MyBBLink = "Thread-Synthetic-Event--700"
    folder = capture_page(tmp_path, client=api)
    unverified = snapshot_from_capture(folder, reuse_basis="Synthetic mapping test only.")
    assert unverified.events[0].first_battle_type is None
    assert unverified.events[0].configuration_source_url is None
    assert (
        unverified.events[0].source_url == "https://worldbeyblade.org/Thread-Synthetic-Event--700"
    )
    verified = {
        "event_title": "Synthetic event",
        "event_url": "https://worldbeyblade.org/Thread-Synthetic-Event--700",
        "source_url": "https://community.worldbeyblade.org/t/synthetic-event/700",
        "verified_on": "2026-12-15",
        "method": "Synthetic stage verification for a legacy event link.",
        "first_battle_type": 1,
        "first_stage_label": "3on3 · 4-point · Swiss",
    }
    snapshot = snapshot_from_capture(
        folder, reuse_basis="Synthetic mapping test only.", stages={"700": verified}
    )
    assert snapshot.events[0].raw["MyBBLink"] == "Thread-Synthetic-Event--700"
    assert snapshot.events[0].source_url == verified["event_url"]
    data = snapshot.model_dump(mode="json")
    data["synthetic"] = True
    import_snapshot(factory, data, allow_synthetic=True)
    replay = import_snapshot(factory, data, allow_synthetic=True)
    assert all(
        replay[key] == 0 for key in ("parts_created", "events_created", "observations_created")
    )
    with factory() as session:
        evidence = load_evidence(session)
        assert evidence.eligible_events == 1
        citation = next(iter(evidence.eligible.values()))[0]
        assert citation["url"] == verified["event_url"]
        assert citation["stage_source_url"] == verified["source_url"]
    with pytest.raises(ValueError, match="URL"):
        snapshot_from_capture(
            folder,
            reuse_basis="Synthetic mapping test only.",
            stages={
                "700": {
                    **verified,
                    "event_url": "https://worldbeyblade.org/Thread-Another-Event--700",
                }
            },
        )
