from copy import deepcopy

import pytest
from sqlalchemy import func, select

from app.db import ComboRecord, Event, ImportRun, Observation, PartRecord, SourcePart
from app.domain.inventory import read_inventory
from app.imports.review import review_snapshot
from app.imports.snapshot import Snapshot, import_snapshot
from app.repository import catalog_part, import_inventory, load_evidence, resolve_part


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_snapshot_replay_and_typed_id_collisions(factory, snapshot):
    first = import_snapshot(factory, snapshot, allow_synthetic=True)
    second = import_snapshot(factory, snapshot, allow_synthetic=True)
    assert first["parts_created"] == 9
    assert (
        second["parts_created"] == second["events_created"] == second["observations_created"] == 0
    )
    with factory() as session:
        assert count(session, PartRecord) == count(session, SourcePart) == 9
        assert (
            count(session, Event) == count(session, Observation) == count(session, ComboRecord) == 1
        )
        evidence = load_evidence(session)
        assert evidence.eligible_events == 1
        assert len(next(iter(evidence.eligible.values()))) == 1
        assert evidence.last_sync


def test_stage_flags_and_players_count_once_per_event(factory, snapshot):
    duplicate = deepcopy(snapshot["events"][0]["observations"][0])
    duplicate["source_row_id"] = "2"
    snapshot["events"][0]["observations"].append(duplicate)
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        assert count(session, Observation) == 2
        evidence = load_evidence(session)
        assert evidence.eligible_events == 1
        assert len(next(iter(evidence.eligible.values()))) == 1


def test_unconfirmed_stage_is_separate_from_primary_ranking(factory, snapshot):
    snapshot["events"][0]["first_battle_type"] = None
    snapshot["events"][0]["finals_battle_type"] = None
    snapshot["events"][0]["configuration_source_url"] = None
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        evidence = load_evidence(session)
        assert evidence.eligible_events == 0
        assert not evidence.eligible
        assert len(evidence.broader) == 1


def test_failures_preserve_evidence_and_last_success(factory, snapshot):
    import_snapshot(factory, snapshot, allow_synthetic=True)
    bad = deepcopy(snapshot)
    bad["events"][0]["observations"][0]["parts"]["blade"] = 999
    with pytest.raises(ValueError, match="Unresolved"):
        import_snapshot(factory, bad, allow_synthetic=True)
    with factory() as session:
        evidence = load_evidence(session)
        assert evidence.eligible_events == 1
        assert count(session, Observation) == 1
        assert session.scalar(select(ImportRun).where(ImportRun.status == "failed"))
    transient = deepcopy(snapshot)
    transient["events"][0]["combo_status"] = "upstream_failure"
    transient["events"][0]["observations"] = []
    transient["events"][0]["first_battle_type"] = None
    transient["events"][0]["finals_battle_type"] = None
    transient["events"][0]["configuration_source_url"] = None
    import_snapshot(factory, transient, allow_synthetic=True)
    with factory() as session:
        assert load_evidence(session).eligible_events == 1
        assert session.scalar(select(Event)).combo_status == "available"


def test_successful_correction_reconciles_observations(factory, snapshot):
    import_snapshot(factory, snapshot, allow_synthetic=True)
    snapshot["events"][0]["observations"][0]["parts"]["blade"] = 2
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        assert count(session, Observation) == 1
        blade = resolve_part(session, "blade", "Test blade 2")
        assert next(iter(load_evidence(session).eligible))[0] == blade.id
    snapshot["events"][0]["observations"] = []
    snapshot["events"][0]["combo_status"] = "absent"
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        assert count(session, Observation) == 0
        assert load_evidence(session).coverage == {"absent": 1}


def test_api_refresh_without_stage_metadata_preserves_verified_mapping(factory, snapshot):
    snapshot["events"][0]["raw"] = {"_deck_scout_stage_verification": {"verified_on": "2026-12-13"}}
    import_snapshot(factory, snapshot, allow_synthetic=True)
    snapshot["events"][0]["first_battle_type"] = None
    snapshot["events"][0]["finals_battle_type"] = None
    snapshot["events"][0]["configuration_source_url"] = None
    snapshot["events"][0]["raw"] = {}
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        assert load_evidence(session).eligible_events == 1

        event = session.scalar(select(Event))
        assert event.raw["_deck_scout_stage_verification"]["verified_on"] == "2026-12-13"


def test_malformed_snapshot_does_not_partially_write(factory, snapshot):
    snapshot["events"][0]["occurred_at"] = "not-a-date"
    with pytest.raises(ValueError):
        import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory() as session:
        assert count(session, Event) == count(session, PartRecord) == 0
        assert session.scalar(select(ImportRun)).status == "failed"


def test_synthetic_fixture_rejected_by_default(factory, snapshot):
    with pytest.raises(ValueError, match="Synthetic"):
        import_snapshot(factory, snapshot)
    with factory() as session:
        assert count(session, Event) == 0


def test_name_aliases_scoped_by_category_and_ambiguity_reported(factory):
    with factory.begin() as session:
        blade = catalog_part(session, "blade", "Same Name", abbreviation="S")
        bit = catalog_part(session, "bit", "Same Name", abbreviation="S")
        assert blade.id != bit.id
        assert resolve_part(session, "bit", "S").id == bit.id
        catalog_part(session, "bit", "Another", abbreviation="S")
        with pytest.raises(ValueError, match="Ambiguous"):
            resolve_part(session, "bit", "S")


def test_local_inventory_retains_quantities_and_unsupported_marker(factory):
    rows = read_inventory("Item,Type,Qty\nStandard,Blade,2\nIntegrated,Blade (built-in ratchet),1")
    with factory.begin() as session:
        first = import_inventory(session, rows)
        second = import_inventory(session, rows)
        assert first == second
        assert first[0]["quantity"] == 2
        assert count(session, PartRecord) == 2
        assert resolve_part(session, "blade", "Integrated").configuration == "integrated"


def test_non_wbo_import_is_namespaced_idempotent_and_preserves_catalog(factory, snapshot):
    import_snapshot(factory, snapshot, allow_synthetic=True)
    with factory.begin() as session:
        part = resolve_part(session, "blade", "Test blade 1")
        part.metadata_json = {"Name": "Test blade 1", "Lifecycle": "available"}
    snapshot["source"] = "ai-athlete-cup"
    event = snapshot["events"][0]
    event["wbo_event_id"] = None
    event["source_url"] = "https://bblovea.netlify.app/record/"
    event["configuration_source_url"] = "https://bblovea.netlify.app/"
    first = import_snapshot(factory, snapshot, allow_synthetic=True)
    replay = import_snapshot(factory, snapshot, allow_synthetic=True)
    assert first["events_created"] == 1
    assert replay["events_created"] == replay["observations_created"] == 0
    with factory() as session:
        assert count(session, Event) == 2
        assert count(session, PartRecord) == 9
        metadata = resolve_part(session, "blade", "Test blade 1").metadata_json
        assert metadata["Lifecycle"] == "available"
        assert load_evidence(session).eligible_events == 2


def test_source_namespace_cannot_relabel_non_wbo_as_wbo(factory, snapshot):
    snapshot["events"][0]["source_url"] = "https://bblovea.netlify.app/record/"
    with pytest.raises(ValueError, match="namespace"):
        import_snapshot(factory, snapshot, allow_synthetic=True)


def test_review_requires_explicit_synthetic_opt_in(factory, snapshot):
    fixture = Snapshot.model_validate(snapshot)
    with pytest.raises(ValueError, match="Synthetic evidence"):
        review_snapshot(factory, fixture)
    preview = review_snapshot(factory, fixture, allow_synthetic=True)
    assert preview["would_create"]["observations_created"] == 1
    with factory() as session:
        assert count(session, PartRecord) == count(session, Event) == count(session, ImportRun) == 0


def test_review_simulates_exact_layouts_without_retaining_rows(factory, assembly_snapshot):
    assembly_snapshot["synthetic"] = False  # Only used with an isolated test schema.
    event = assembly_snapshot["events"][0]
    event["observations"][1].update(first=False, finals=True)
    event["finals_battle_type"] = 2
    preview = review_snapshot(factory, Snapshot.model_validate(assembly_snapshot))
    report = preview["events"][1]
    assert report["local_id"] == event["local_id"]
    assert report["stage_source_url"] == event["configuration_source_url"]
    assert preview["would_create"]["observations_created"] == 5
    standard, integrated, cx, cxe = report["observations"]
    assert standard["eligible_3on3_stage"]
    assert integrated["assembly_status"] == "integrated"
    assert not integrated["eligible_3on3_stage"]
    assert [part["role"] for part in integrated["components"]] == ["blade", "bit"]
    assert {part["role"] for part in cx["components"]} == {
        "lockChip",
        "blade",
        "assistBlade",
        "ratchet",
        "bit",
    }
    assert {part["role"] for part in cxe["components"]} == {
        "lockChip",
        "overBlade",
        "blade",
        "assistBlade",
        "ratchet",
        "bit",
    }
    with factory() as session:
        for model in (ImportRun, Event, Observation, PartRecord):
            assert count(session, model) == 0

    applied = import_snapshot(factory, assembly_snapshot)
    assert applied["observations_created"] == preview["would_create"]["observations_created"]
    replay = review_snapshot(factory, Snapshot.model_validate(assembly_snapshot))
    assert not any(replay["would_create"].values())


def test_review_discloses_removal_and_preservation_without_applying_either(factory, snapshot):
    import_snapshot(factory, snapshot, allow_synthetic=True)
    snapshot["synthetic"] = False
    event = snapshot["events"][0]
    event.update(combo_status="absent", observations=[])
    preview = review_snapshot(factory, Snapshot.model_validate(snapshot))["events"][0]
    assert preview["removed_source_row_ids"] == ["1"]
    assert preview["observations"] == []
    event["combo_status"] = "upstream_failure"
    preview = review_snapshot(factory, Snapshot.model_validate(snapshot))["events"][0]
    assert preview["incoming_status"] == "upstream_failure"
    assert preview["combo_status"] == "available"
    assert preview["removed_source_row_ids"] == []
    assert preview["observations"][0]["source_row_id"] == "1"
    with factory() as session:
        assert count(session, ImportRun) == count(session, Observation) == 1


def test_import_rejects_independent_batch_fields(factory, snapshot):
    snapshot.update(synthetic=False, complete_window=True, discovery_log=[])
    with pytest.raises(ValueError, match="Extra inputs"):
        import_snapshot(factory, snapshot)
    with factory() as session:
        assert count(session, Observation) == count(session, Event) == 0
