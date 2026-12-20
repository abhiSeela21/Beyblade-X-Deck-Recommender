from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db import PartRecord
from app.domain.assemblies import ROLES
from app.imports.snapshot import import_snapshot
from app.main import create_app
from tests.test_meta_api import database_contents


@pytest.fixture
def finder(factory, assembly_snapshot):
    first, second = assembly_snapshot["events"]
    first.update(occurred_at="2026-12-11T04:00:00Z", timezone="America/Chicago")
    second.update(occurred_at="2026-12-10T12:00:00Z", timezone="America/Chicago")
    template = deepcopy(first["observations"][0])
    first["observations"] += [
        {**template, "source_row_id": "5", "placement": None},
        {**template, "source_row_id": "6", "placement": 2},
        {**template, "source_row_id": "7", "parts": {"blade": 3, "ratchet": 2, "bit": 3}},
    ]
    old = deepcopy(first)
    old.update(local_id="old", wbo_event_id=102, occurred_at="2026-10-01T12:00:00Z")
    old["observations"] = [
        {**template, "parts": {"blade": 1, "ratchet": 3, "bit": 2}},
        {**template, "source_row_id": "2", "parts": {"blade": 1, "bit": 4}},
    ]
    broader = deepcopy(first)
    broader.update(
        local_id="broader",
        wbo_event_id=103,
        occurred_at="2026-12-15T12:00:00Z",
        first_battle_type=2,
        finals_battle_type=2,
    )
    broader["observations"] = [template]
    pending = deepcopy(first)
    pending.update(
        local_id="pending",
        wbo_event_id=104,
        occurred_at="2026-12-30T12:00:00Z",
        combo_status="pending",
        observations=[],
    )
    assembly_snapshot["events"] = [first, second, old, broader, pending]
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    assert (
        import_snapshot(factory, assembly_snapshot, allow_synthetic=True)["observations_created"]
        == 0
    )
    with TestClient(create_app(factory)) as client:
        yield client


def test_combo_counts_scope_local_dates_sorting_and_pagination(finder):
    part = next(p for p in finder.get("/parts").json()["parts"] if p["name"] == "Test bit 1")
    params = {"part_id": part["id"], "role": "bit"}
    response = finder.get("/api/meta/combos", params=params)
    assert response.status_code == 200
    data = response.json()
    assert data["anchor_date"] == "2026-12-10"
    assert data["window_start"] == "2026-11-10"
    assert data["dataset_observations"] == 8
    assert data["dataset_distinct_events"] == 2
    assert data["complete_observations"] == 7
    assert data["excluded_incomplete_observations"] == 1
    assert data["denominator_observations"] == 5
    assert data["distinct_events"] == 2
    assert data["coverage"]["by_status"] == {"available": 4, "pending": 1}
    assert data["coverage"]["window_events"] == 2
    assert data["total_combos"] == 2
    assert [c["observation_count"] for c in data["combos"]] == [3, 2]
    assert [c["distinct_events"] for c in data["combos"]] == [1, 2]
    assert [c["share_pct"] for c in data["combos"]] == [60.0, 40.0]
    assert data["combos"][0]["placement_known_observations"] == 2
    assert data["combos"][0]["first_place_observations"] == 1
    assert len(data["combos"][0]["events"]) == 1
    assert [c["rank"] for c in data["combos"]] == [1, 2]

    by_events = finder.get("/api/meta/combos", params={**params, "sort": "events"}).json()
    assert [c["distinct_events"] for c in by_events["combos"]] == [2, 1]
    pages = [
        finder.get("/api/meta/combos", params={**params, "limit": 1, "offset": offset}).json()
        for offset in (0, 1, 2)
    ]
    assert pages[0]["has_more"] is True
    assert pages[1]["has_more"] is False
    assert pages[2]["combos"] == []
    assert pages[0]["combos"] + pages[1]["combos"] == data["combos"]
    assert all(p["denominator_observations"] == 5 for p in pages)
    assert pages[1]["combos"][0]["rank"] == 2


def test_citations_keep_individual_rows_and_stage_scope_across_explorer(factory, snapshot):
    event = snapshot["events"][0]
    event["finals_battle_type"] = 2
    first = event["observations"][0]
    first["finals"] = True
    event["observations"] += [
        {**first, "source_row_id": "final-only", "first": False},
        {**first, "source_row_id": "unreported", "first": False, "finals": False},
    ]
    import_snapshot(factory, snapshot, allow_synthetic=True)

    organizer = deepcopy(snapshot)
    organizer["source"] = "ai-athlete-cup"
    cup = organizer["events"][0]
    cup.update(
        wbo_event_id=None,
        source_url="https://bblovea.netlify.app/record/",
        configuration_source_url="https://bblovea.netlify.app/",
        observations=[{**first, "finals": False}],
    )
    import_snapshot(factory, organizer, allow_synthetic=True)

    with TestClient(create_app(factory)) as client:
        blade = next(p for p in client.get("/parts").json()["parts"] if p["name"] == "Test blade 1")
        params = {"part_id": blade["id"], "window": "all"}
        [eligible] = client.get("/api/meta/combos", params=params).json()["combos"]
        for citation in eligible["events"]:
            assert [row["source_row_id"] for row in citation["observations"]] == ["1"]
        [broader] = client.get("/api/meta/combos", params={**params, "dataset": "broader"}).json()[
            "combos"
        ]
        wbo, cup = broader["events"]
        assert [wbo["source"], cup["source"]] == ["wbo", "ai-athlete-cup"]
        assert wbo["source_event_id"] == event["local_id"]
        assert wbo["stage_source_url"] == event["configuration_source_url"]
        assert (wbo["first_battle_type"], wbo["finals_battle_type"]) == (1, 2)
        rows = wbo["observations"]
        assert [(row["first"], row["finals"], row["eligible_3on3_stage"]) for row in rows] == [
            (True, True, True),
            (False, True, False),
            (False, False, False),
        ]
        scope = {"window": "all", "dataset": "broader"}
        details = client.get(f"/api/meta/blades/{blade['id']}", params=scope).json()
        [build] = details["build_breakdown"]["builds"]
        meta = client.get("/api/meta/blades", params=scope).json()
        [top_build] = meta["blades"][0]["top_combos"]
        assert build["events"] == top_build["events"] == broader["events"]


@pytest.mark.parametrize("role", ROLES)
def test_every_component_role_can_be_primary_and_preserves_layout(finder, role):
    picker = finder.get("/api/meta/parts", params={"role": role})
    assert picker.status_code == 200
    part = next(p for p in picker.json()["parts"] if p["observation_count"])
    response = finder.get("/api/meta/combos", params={"part_id": part["part_id"], "role": role})
    assert response.status_code == 200
    assert response.json()["combos"]
    for combo in response.json()["combos"]:
        assert any(
            c["role"] == role and c["part_id"] == part["part_id"] for c in combo["components"]
        )
        assert combo["part_ids"] == [c["part_id"] for c in combo["components"]]
        assert combo["assembly_status"] != "incomplete"


def test_integrated_combined_secondary_filters_and_dataset_anchor(finder):
    catalog = finder.get("/parts").json()["parts"]
    integrated = next(p for p in catalog if p["configuration"] == "integrated")
    ratchets = [p for p in catalog if p["kind"] == "ratchet"]
    params = {"part_id": integrated["id"]}
    result = finder.get("/api/meta/combos", params=params).json()
    assert [c["role"] for c in result["combos"][0]["components"]] == ["blade", "bit"]
    assert result["combos"][0]["integrated"] is True
    assert (
        finder.get("/api/meta/combos", params={**params, "ratchet_id": ratchets[0]["id"]}).json()[
            "combos"
        ]
        == []
    )
    bit = result["combos"][0]["components"][-1]["part_id"]
    assert (
        finder.get("/api/meta/combos", params={**params, "bit_id": bit}).json()[
            "denominator_observations"
        ]
        == 1
    )

    combined = next(p for p in catalog if p["configuration"] == "combined")
    params = {"part_id": combined["id"], "role": "bit"}
    current = finder.get("/api/meta/combos", params=params).json()
    assert current["combos"] == []
    assert current["anchor_date"] == "2026-12-10"  # dataset anchor, not the rare part's old date
    all_data = finder.get("/api/meta/combos", params={**params, "window": "all"}).json()
    assert len(all_data["combos"][0]["components"]) == 2
    broader = finder.get(
        "/api/meta/combos", params={**params, "window": "all", "dataset": "broader"}
    ).json()
    assert broader["dataset_observations"] == 11
    assert broader["anchor_date"] == "2026-12-15"
    assert "Broader imported" in broader["dataset_label"]

    conflict = finder.get(
        "/api/meta/combos",
        params={"part_id": ratchets[0]["id"], "role": "ratchet", "ratchet_id": ratchets[1]["id"]},
    )
    assert conflict.status_code == 200
    assert conflict.json()["combos"] == []


def test_picker_includes_zero_evidence_and_counts_complete_all_imported(finder):
    result = finder.get("/api/meta/parts?role=lockChip").json()
    assert result["window"] == "all"
    assert result["window_start"] == "2026-10-01"
    assert result["dataset_observations"] == 10
    assert result["complete_observations"] == result["denominator_observations"] == 9
    assert sorted(p["observation_count"] for p in result["parts"]) == [0, 3]
    zero = next(p for p in result["parts"] if p["observation_count"] == 0)
    empty = finder.get(
        "/api/meta/combos", params={"part_id": zero["part_id"], "role": "lockChip"}
    ).json()
    assert empty["combos"] == []
    assert empty["denominator_observations"] == 0
    assert empty["distinct_events"] == empty["total_combos"] == 0


def test_simple_source_projection_and_database_immutability(factory, simple_snapshot):
    import_snapshot(factory, simple_snapshot, allow_synthetic=True)
    before = database_contents(factory)
    with TestClient(create_app(factory)) as client:
        simple = next(
            p for p in client.get("/parts").json()["parts"] if p["configuration"] == "simple_only"
        )
        result = client.get("/api/meta/combos", params={"part_id": simple["id"]})
        assert result.status_code == 200
        assert len(result.json()["combos"]) == 1
        configs = [c["configuration"] for c in result.json()["combos"][0]["components"]]
        assert configs == ["simple_only", "simple", "conventional"]
        picker = client.get("/api/meta/parts?role=ratchet").json()
        assert (
            next(p for p in picker["parts"] if p["configuration"] == "simple")["observation_count"]
            == 1
        )
    assert database_contents(factory) == before
    with factory() as session:
        assert session.get(PartRecord, simple["id"]).configuration == "unknown"


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"part_id": 0},
        {"part_id": 1, "role": "CX"},
        {"part_id": 1, "ratchet_id": -1},
        {"part_id": 1, "bit_id": 0},
        {"part_id": 1, "window": "2m"},
        {"part_id": 1, "dataset": "all"},
        {"part_id": 1, "sort": "win_rate"},
        {"part_id": 1, "limit": 101},
        {"part_id": 1, "offset": -1},
    ],
)
def test_combo_invalid_query_parameters(factory, params):
    with TestClient(create_app(factory)) as client:
        assert client.get("/api/meta/combos", params=params).status_code == 422


def test_part_id_errors_picker_validation_and_empty_database(factory):
    with TestClient(create_app(factory)) as client:
        assert client.get("/api/meta/combos?part_id=999999").status_code == 404
        empty = client.get("/api/meta/parts").json()
        assert empty["parts"] == []
        assert empty["anchor_date"] is None
        assert empty["denominator_observations"] == 0
        assert client.get("/api/meta/parts?role=unknown").status_code == 422
        assert client.get("/api/meta/parts?dataset=all").status_code == 422


def test_wrong_kind_ids_and_queries_do_not_change_recommendations(finder, factory):
    catalog = finder.get("/parts").json()["parts"]
    blade = next(p for p in catalog if p["kind"] == "blade")
    assert (
        finder.get("/api/meta/combos", params={"part_id": blade["id"], "role": "bit"}).status_code
        == 422
    )
    assert (
        finder.get(
            "/api/meta/combos", params={"part_id": blade["id"], "ratchet_id": blade["id"]}
        ).status_code
        == 422
    )
    assert (
        finder.get(
            "/api/meta/combos", params={"part_id": blade["id"], "bit_id": 999999}
        ).status_code
        == 404
    )
    request = {"inventory": [{"part_id": p["id"], "quantity": 2} for p in catalog]}
    original = finder.post("/recommendations", json=request).json()
    assert original["status"] == "ok"
    before = database_contents(factory)
    assert finder.get("/api/meta/combos", params={"part_id": blade["id"]}).status_code == 200
    assert finder.get("/api/meta/parts").status_code == 200
    assert database_contents(factory) == before
    after = finder.post("/recommendations", json=request).json()
    assert after["lineups"] == original["lineups"]
    assert after["scoring_version"] == original["scoring_version"]
    assert after["evidence"] == original["evidence"]


@pytest.mark.parametrize("path", ["/api/meta/parts", "/api/meta/combos?part_id=1"])
def test_combo_database_errors_use_safe_503(path):
    class UnavailableSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def scalars(self, *args):
            raise OperationalError("private SQL", {}, Exception("secret connection URL"))

    with TestClient(create_app(UnavailableSession)) as client:
        response = client.get(path)
        assert response.status_code == 503
        assert response.json() == {
            "detail": "Database unavailable. Follow the local setup steps in the README."
        }
