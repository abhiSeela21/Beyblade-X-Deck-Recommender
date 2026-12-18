from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db import Base
from app.imports.snapshot import import_snapshot
from app.main import create_app


def database_contents(factory):
    with factory() as session:
        return {
            table.name: [
                dict(row)
                for row in session.execute(
                    table.select().order_by(*table.primary_key.columns)
                ).mappings()
            ]
            for table in Base.metadata.sorted_tables
        }


def test_meta_empty_database_and_documented_query_defaults(factory):
    with TestClient(create_app(factory)) as client:
        response = client.get("/api/meta/blades")
        assert response.status_code == 200
        assert (
            response.json()
            == client.get("/api/meta/blades?window=1m&dataset=eligible&sort=share").json()
        )
        data = response.json()
        assert data["blades"] == []
        assert data["anchor_date"] is None
        assert data["window_start"] is None
        assert data["window_end"] is None
        assert data["denominator_observations"] == data["distinct_events"] == 0
        assert data["coverage"]["window_sources"] == []
        assert data["dataset_label"] == "Eligible 3on3 reports"
        parameters = client.get("/openapi.json").json()["paths"]["/api/meta/blades"]["get"][
            "parameters"
        ]
        assert {p["name"] for p in parameters} == {"window", "dataset", "sort"}


@pytest.mark.parametrize(
    "parameter,value", [("window", "2m"), ("dataset", "all"), ("sort", "win_rate")]
)
def test_meta_invalid_filters_return_422(factory, parameter, value):
    with TestClient(create_app(factory)) as client:
        response = client.get("/api/meta/blades", params={parameter: value})
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["query", parameter]


def test_meta_filters_local_dates_counts_sorts_and_replay(factory, snapshot):
    first = snapshot["events"][0]
    first.update(occurred_at="2026-12-11T04:00:00Z", timezone="America/Chicago")
    template = first["observations"][0]
    first["observations"] = [
        {**template, "source_row_id": str(i), "placement": None} for i in range(1, 4)
    ]
    old = deepcopy(first)
    old.update(local_id="old", wbo_event_id=101, occurred_at="2026-10-01T12:00:00Z")
    old["observations"] = [{**template, "parts": {"blade": 2, "ratchet": 2, "bit": 2}}]
    recent = deepcopy(old)
    recent.update(local_id="recent", wbo_event_id=102, occurred_at=first["occurred_at"])
    broader = deepcopy(first)
    broader.update(
        local_id="broader",
        wbo_event_id=103,
        occurred_at="2026-12-15T12:00:00Z",
        first_battle_type=2,
        finals_battle_type=2,
    )
    broader["observations"] = [{**template, "parts": {"blade": 3, "ratchet": 3, "bit": 3}}]
    pending = deepcopy(first)
    pending.update(
        local_id="pending",
        wbo_event_id=104,
        occurred_at="2026-12-20T12:00:00Z",
        combo_status="pending",
        observations=[],
    )
    snapshot["events"] = [first, old, recent, broader, pending]
    import_snapshot(factory, snapshot, allow_synthetic=True)
    assert import_snapshot(factory, snapshot, allow_synthetic=True)["observations_created"] == 0
    before = database_contents(factory)
    with TestClient(create_app(factory)) as client:
        current = client.get("/api/meta/blades").json()
        assert current["anchor_date"] == "2026-12-10"
        assert current["denominator_observations"] == 4
        assert current["distinct_events"] == 2
        assert current["coverage"]["by_status"] == {"available": 4, "pending": 1}
        assert current["coverage"]["window_events"] == 2
        assert current["blades"][0]["share_pct"] == 75.0
        assert current["blades"][0]["observation_count"] == 3
        assert current["blades"][0]["distinct_events"] == 1
        assert current["blades"][0]["placement_known_observations"] == 0
        assert current["blades"][0]["top_combos"][0]["observation_count"] == 3
        all_data = client.get("/api/meta/blades?window=all").json()
        assert all_data["denominator_observations"] == 5
        assert all_data["window_start"] == "2026-10-01"
        for sort in ("events", "first_place_count"):
            sorted_data = client.get("/api/meta/blades", params={"window": "all", "sort": sort})
            assert sorted_data.status_code == 200
            assert sorted_data.json()["blades"][0]["name"] == "Test blade 2"
        broader_data = client.get("/api/meta/blades?dataset=broader&window=all").json()
        assert broader_data["anchor_date"] == "2026-12-15"
        assert broader_data["denominator_observations"] == 6
        assert "Broader imported" in broader_data["dataset_label"]
    assert database_contents(factory) == before


def test_meta_mixed_components_and_recommendations_remain_unchanged(factory, assembly_snapshot):
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},2" for p in assembly_snapshot["parts"]
    )
    with TestClient(create_app(factory)) as client:
        inventory = client.post("/inventory/import", json={"csv_text": csv}).json()["inventory"]
        request = {"inventory": inventory}
        original = client.post("/recommendations", json=request).json()
        assert original["status"] == "ok"
        before = database_contents(factory)
        response = client.get("/api/meta/blades?window=all")
        assert response.status_code == 200
        data = response.json()
        combos = [combo for blade in data["blades"] for combo in blade["top_combos"]]
        assert sorted(len(c["components"]) for c in combos) == [2, 3, 5, 6]
        assert all(c["assembly_status"] != "incomplete" for c in combos)
        integrated = next(c for c in combos if c["integrated"])
        assert [c["role"] for c in integrated["components"]] == ["blade", "bit"]
        assert database_contents(factory) == before
        after = client.post("/recommendations", json=request).json()
        assert after["lineups"] == original["lineups"]
        assert after["scoring_version"] == original["scoring_version"]
        assert after["evidence"] == original["evidence"]
        assert client.get("/recommendations/" + original["recommendation_id"]).json() == original


def test_meta_database_failure_uses_safe_existing_error_response():
    class UnavailableSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def scalars(self, *args):
            raise OperationalError("SELECT private_data", {}, Exception("secret connection URL"))

    with TestClient(create_app(UnavailableSession)) as client:
        response = client.get("/api/meta/blades")
        assert response.status_code == 503
        assert response.json() == {
            "detail": "Database unavailable. Follow the local setup steps in the README."
        }
