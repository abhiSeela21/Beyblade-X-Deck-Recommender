from copy import deepcopy

from fastapi.testclient import TestClient

from app.imports.snapshot import import_snapshot
from app.main import create_app
from tests.test_meta_api import database_contents


def get_details(client, part_id, **params):
    response = client.get(f"/api/meta/blades/{part_id}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def catalog_ids(client):
    return {part["name"]: part["id"] for part in client.get("/parts").json()["parts"]}


def test_blade_details_empty_unknown_and_validation(factory, snapshot):
    with TestClient(create_app(factory)) as client:
        assert client.get("/api/meta/blades/1").status_code == 404
        snapshot["events"] = []
        import_snapshot(factory, snapshot, allow_synthetic=True)
        ids = catalog_ids(client)
        blade_id = ids["Test blade 1"]
        data = get_details(client, blade_id)
        assert data["blade"]["system"] is data["blade"]["source_url"] is None
        assert data["blade"]["ratchet_integrated"] is data["blade"]["simple_ratchets_only"] is None
        assert data["blade"]["aliases"] == []
        assert data["window_stats"]["rank"] is data["window_stats"]["share_pct"] is None
        assert data["all_imported_stats"]["first_observed_event_date"] is None
        assert data["rank_scope"]["ranked_blades"] == 0
        assert data["denominator_observations"] == data["distinct_events"] == 0
        assert data["window_start"] is data["window_end"] is None
        assert (
            data["build_breakdown"]["builds"]
            == data["trends"]["weekly"]
            == data["trends"]["monthly"]
            == []
        )
        assert client.get(f"/api/meta/blades/{ids['Test bit 1']}").status_code == 422
        for path in ("0", "-1", "invalid"):
            assert client.get(f"/api/meta/blades/{path}").status_code == 422
        for param in ({"dataset": "other"}, {"sort": "win_rate"}, {"window": "2m"}):
            assert client.get(f"/api/meta/blades/{blade_id}", params=param).status_code == 422


def test_blade_details_scopes_rank_coverage_and_event_local_dates(factory, snapshot):
    first = snapshot["events"][0]
    template = first["observations"][0]
    blade2 = {"blade": 2, "ratchet": 2, "bit": 2}

    def event(name, timestamp, observations, **extra):
        return {
            **deepcopy(first),
            "local_id": name,
            "wbo_event_id": None,
            "timezone": "America/Chicago",
            "occurred_at": timestamp,
            "observations": [
                {**template, **observation, "source_row_id": str(i)}
                for i, observation in enumerate(observations)
            ],
            **extra,
        }

    snapshot["events"] = [
        event(
            "early-broader", "2026-10-02T04:00:00Z", [{}], first_battle_type=2, finals_battle_type=2
        ),
        event("early-eligible", "2026-11-01T04:00:00Z", [{}]),
        event("before-boundary", "2026-11-10T04:00:00Z", [{}]),
        event("boundary", "2026-11-11T04:00:00Z", [{"parts": blade2}]),
        event(
            "december-first",
            "2026-12-08T04:00:00Z",
            [
                *[{"placement": None} for _ in range(5)],
                {"parts": {"blade": 1, "bit": 1}, "placement": None},
                {"placement": None, "first": False},
            ],
            finals_battle_type=2,
        ),
        event("december-second", "2026-12-11T04:00:00Z", [{"parts": blade2}] * 4),
        event(
            "latest-broader",
            "2026-12-15T12:00:00Z",
            [{"parts": blade2}],
            first_battle_type=2,
            finals_battle_type=2,
        ),
        event("pending", "2026-12-31T12:00:00Z", [], combo_status="pending"),
    ]
    import_snapshot(factory, snapshot, allow_synthetic=True)
    before = database_contents(factory)
    with TestClient(create_app(factory)) as client:
        ids = catalog_ids(client)
        blade_id = ids["Test blade 1"]
        data = get_details(client, blade_id)
        assert data == get_details(client, blade_id, window="1m", dataset="eligible", sort="share")
        assert (data["window_start"], data["window_end"], data["anchor_date"]) == (
            "2026-11-10",
            "2026-12-10",
            "2026-12-10",
        )
        assert data["denominator_observations"] == 11
        assert data["distinct_events"] == 3
        assert data["rank_scope"] == {"sort": "share", "ranked_blades": 2}
        assert data["window_stats"] == {
            "rank": 1,
            "observation_count": 6,
            "distinct_events": 1,
            "share_pct": 54.5,
            "first_place_observations": 0,
            "placement_known_observations": 0,
        }
        assert data["all_imported_stats"] == {
            "first_observed_event_date": "2026-10-31",
            "observation_count": 8,
            "distinct_events": 3,
        }
        breakdown = data["build_breakdown"]
        assert breakdown["denominator_observations"] == 6
        assert breakdown["complete_observations"] == 5
        assert breakdown["excluded_incomplete_observations"] == 1
        assert len(breakdown["builds"]) == 1
        assert breakdown["builds"][0]["within_blade_share_pct"] == 83.3

        for sort, rank in (("share", 1), ("events", 2), ("first_place_count", 2)):
            detail = get_details(client, blade_id, sort=sort)
            meta = client.get("/api/meta/blades", params={"sort": sort}).json()
            row = next(blade for blade in meta["blades"] if blade["part_id"] == blade_id)
            assert detail["window_stats"]["rank"] == row["rank"] == rank
            assert detail["coverage"] == meta["coverage"]

        trends = data["trends"]
        weekly = trends["weekly"]
        assert trends["minimum_distinct_events"] == 2
        assert trends["minimum_observations"] == 10
        assert (weekly[0]["start_date"], weekly[0]["end_date"]) == ("2026-11-10", "2026-11-15")
        assert weekly[0]["partial_period"] and weekly[0]["coverage_status"] == "sparse"
        assert weekly[0]["share_pct"] == 0.0
        assert weekly[1]["coverage_status"] == "no_reports" and weekly[1]["share_pct"] is None
        assert weekly[-1] == {
            "start_date": "2026-12-07",
            "end_date": "2026-12-10",
            "partial_period": True,
            "observation_count": 6,
            "distinct_events": 1,
            "denominator_observations": 10,
            "denominator_distinct_events": 2,
            "share_pct": 60.0,
            "coverage_status": "sufficient",
        }
        monthly = trends["monthly"]
        assert [p["start_date"] for p in monthly] == ["2026-11-10", "2026-12-01"]
        assert sum(p["denominator_observations"] for p in monthly) == 11
        assert sum(p["observation_count"] for p in monthly) == 6
        assert monthly[-1]["share_pct"] == 60.0

        broader = get_details(client, blade_id, dataset="broader")
        assert broader["anchor_date"] == "2026-12-15"
        assert broader["denominator_observations"] == 12
        assert broader["window_stats"]["observation_count"] == 7
        assert broader["all_imported_stats"]["first_observed_event_date"] == "2026-10-01"

        unreported = get_details(client, ids["Test blade 3"])
        assert unreported["window_stats"]["rank"] is None
        assert unreported["window_stats"]["share_pct"] == 0.0
        assert unreported["build_breakdown"]["builds"] == []
        assert unreported["trends"]["weekly"][-1]["share_pct"] == 0.0
    assert database_contents(factory) == before


def test_blade_details_assembly_specs_and_unchanged_recommendations(factory, assembly_snapshot):
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},2" for p in assembly_snapshot["parts"]
    )
    with TestClient(create_app(factory)) as client:
        ids = catalog_ids(client)
        inventory = client.post("/inventory/import", json={"csv_text": csv}).json()["inventory"]
        request = {"inventory": inventory}
        original = client.post("/recommendations", json=request).json()
        assert original["status"] == "ok"
        before = database_contents(factory)
        for name, system, configuration, roles in (
            ("Test blade 1", "BX", "conventional", ["blade", "ratchet", "bit"]),
            ("BulletGriffon", "UXE", "integrated", ["blade", "bit"]),
            ("Brave", "CX", "modular", ["blade", "lockChip", "assistBlade", "ratchet", "bit"]),
            (
                "Blitz",
                "CXE",
                "modular",
                ["blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit"],
            ),
        ):
            detail = get_details(client, ids[name], window="all")
            blade = detail["blade"]
            assert blade["configuration"] == configuration
            assert blade["system"] == system
            assert blade["ratchet_integrated"] is (configuration == "integrated")
            assert blade["cx_modular"] is (configuration == "modular")
            assert blade["source_url"] == "https://leagues.worldbeyblade.org/api/parts/x"
            [build] = detail["build_breakdown"]["builds"]
            assert build["integrated"] is (configuration == "integrated")
            assert build["cx_modular"] is (configuration == "modular")
            assert [c["role"] for c in build["components"]] == roles
            assert build["within_blade_share_pct"] == 100.0
        assert database_contents(factory) == before
        after = client.post("/recommendations", json=request).json()
        for key in ("lineups", "scoring_version", "evidence"):
            assert after[key] == original[key]


def test_blade_details_simple_layout_and_display_aliases(factory, simple_snapshot):
    blade = next(part for part in simple_snapshot["parts"] if part["name"] == "ClockMirage")
    blade["raw"]["Aliases"] = ["Mirage Clock"]
    blade["aliases"].append("Lookup-only spelling")
    observations = simple_snapshot["events"][0]["observations"]
    observations.append({**observations[0], "source_row_id": "4", "parts": {"blade": 4, "bit": 4}})
    import_snapshot(factory, simple_snapshot, allow_synthetic=True)
    with TestClient(create_app(factory)) as client:
        data = get_details(client, catalog_ids(client)["ClockMirage"])
        assert data["blade"]["aliases"] == ["Mirage Clock"]
        assert data["blade"]["configuration"] == "simple_only"
        assert data["blade"]["simple_ratchets_only"] is True
        assert data["blade"]["ratchet_integrated"] is False
        breakdown = data["build_breakdown"]
        assert breakdown["denominator_observations"] == 2
        assert breakdown["excluded_incomplete_observations"] == 1
        [build] = breakdown["builds"]
        assert [p["configuration"] for p in build["components"]] == [
            "simple_only",
            "simple",
            "conventional",
        ]


def test_blade_details_returns_all_builds_including_combined_bit(factory, assembly_snapshot):
    first = assembly_snapshot["events"][0]
    template = first["observations"][0]
    first["observations"] += [
        {
            **template,
            "source_row_id": f"cx-{ratchet}-{bit}",
            "parts": {"blade": 3, "lockChip": 1, "assistBlade": 1, "ratchet": ratchet, "bit": bit},
        }
        for ratchet in (1, 3)
        for bit in (1, 2, 3)
    ]
    first["observations"].append(
        {
            **template,
            "source_row_id": "cx-combined",
            "parts": {"blade": 3, "lockChip": 1, "assistBlade": 1, "bit": 4},
        }
    )
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    with TestClient(create_app(factory)) as client:
        detail = get_details(client, catalog_ids(client)["Brave"])
        builds = detail["build_breakdown"]["builds"]
        assert len(builds) == detail["build_breakdown"]["complete_observations"] == 8
        combined = next(build for build in builds if build["integrated"])
        assert combined["cx_modular"]
        assert [c["role"] for c in combined["components"]] == [
            "blade",
            "lockChip",
            "assistBlade",
            "bit",
        ]
        assert combined["components"][-1]["configuration"] == "combined"
