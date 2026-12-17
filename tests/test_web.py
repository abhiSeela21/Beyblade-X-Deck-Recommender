from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from app.domain.inventory import read_inventory
from app.domain.models import DRAFT_RULESET
from app.imports.snapshot import import_snapshot
from app.main import SAMPLE, create_app
from app.repository import import_inventory


@pytest.fixture
def client(factory):
    with factory.begin() as session:
        import_inventory(session, read_inventory(SAMPLE.read_text()))
    with TestClient(create_app(factory)) as client:
        yield client


def request_inventory(client):
    return {
        "inventory": client.get("/inventory/sample").json()["inventory"],
        "ruleset": DRAFT_RULESET.id,
    }


def test_home_catalog_and_health(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "WBO X 3on3 base rules" in response.text
    assert "fonts.googleapis" not in response.text
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/parts").json()["parts"]) == 9
    assert client.get("/static/app.js").status_code == 200


def test_provisional_preview_and_saved_explanation(client):
    request = request_inventory(client)
    assert client.post("/recommendations", json=request).json()["status"] == "unsupported_ruleset"
    request["allow_provisional"] = True
    response = client.post("/recommendations", json=request)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "provisional"
    assert len(result["lineups"]) == 3
    assert result["evidence"]["eligible_events"] == 0
    saved = client.get(f"/recommendations/{result['recommendation_id']}").json()
    assert saved == result
    explanation = client.post(
        "/recommendations/explain", json={"recommendation_id": result["recommendation_id"]}
    ).json()
    assert explanation["method"] == "deterministic"
    assert "not a WBO legality result" in explanation["text"]
    assert explanation["citations"] == []


def test_csv_bom_and_unsupported_configuration(client):
    csv_text = "\ufeffItem,Type,Status,Qty,Notes\n"
    csv_text += "Integrated,Blade (built-in ratchet),Meta,1,99%"
    response = client.post(
        "/inventory/import",
        json={"csv_text": csv_text},
    )
    assert response.status_code == 200
    assert response.json()["inventory"][0]["quantity"] == 1
    part = next(part for part in response.json()["parts"] if part["name"] == "Integrated")
    assert part["configuration"] == "integrated"
    bad = client.post("/inventory/import", json={"csv_text": "Item,Type,Qty\nBad,Blade,no"})
    assert bad.status_code == 422
    assert len(client.get("/parts").json()["parts"]) == 10


def test_invalid_unknown_and_duplicate_parts_rejected(client):
    assert (
        client.post(
            "/recommendations",
            json={
                "inventory": [{"part_id": 99999, "quantity": 1}],
                "allow_provisional": True,
            },
        ).status_code
        == 422
    )
    item = request_inventory(client)["inventory"][0]
    assert client.post("/recommendations", json={"inventory": [item, item]}).status_code == 422
    assert (
        client.post(
            "/recommendations", json={"inventory": [{"part_id": 1, "quantity": -1}]}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/recommendations", json={**request_inventory(client), "ruleset": "unknown"}
        ).json()["status"]
        == "unsupported_ruleset"
    )


def test_direct_validator_never_certifies_preview(client):
    request = request_inventory(client)
    request["allow_provisional"] = True
    result = client.post("/recommendations", json=request).json()
    request["combos"] = [combo["part_ids"] for combo in result["lineups"][0]["combos"]]
    validated = client.post("/validate", json=request).json()
    assert validated["legal"] is None
    assert validated["preview_valid"] is True
    request["combos"] = [request["combos"][0]] * 3
    assert client.post("/validate", json=request).json()["preview_valid"] is False


def test_evidence_routes_keep_tournament_ids_distinct(client, factory, snapshot):
    import_snapshot(factory, snapshot, allow_synthetic=True)
    events = client.get("/tournaments").json()["tournaments"]
    assert len(events) == 1
    event = client.get(f"/tournaments/{events[0]['event_id']}").json()
    assert event["wbo_event_id"] == 100
    assert event["first_battle_type"] == 1
    assert event["observations"][0]["first"] is True
    assert event["observations"][0]["finals"] is True
    assert event["observations"][0]["components"]
    page = client.get("/events")
    assert page.status_code == 200
    assert "Test blade 1" in page.text
    assert "ELIGIBLE 3ON3 STAGE" in page.text
    assert client.get("/evidence").json()["eligible_events"] == 1
    assert client.get("/tournaments/99999").status_code == 404
    assert client.get("/recommendations/unknown").status_code == 404


def test_imported_3on3_reports_drive_inventory_rankings_end_to_end(client, factory, snapshot):
    first = snapshot["events"][0]
    template = first["observations"][0]
    first["observations"] = [
        {
            **deepcopy(template),
            "source_row_id": str(number),
            "parts": {kind: number for kind in ("blade", "ratchet", "bit")},
        }
        for number in range(1, 4)
    ]
    # Repeat one combo/player report inside an event without adding another event support.
    first["observations"].append({**deepcopy(first["observations"][0]), "source_row_id": "4"})
    second = deepcopy(first)
    second.update(local_id="fixture-event-2", wbo_event_id=101)
    second["observations"] = [deepcopy(first["observations"][0])]
    unverified = deepcopy(second)
    unverified.update(
        local_id="fixture-event-3",
        wbo_event_id=102,
        first_battle_type=None,
        finals_battle_type=None,
        configuration_source_url=None,
    )
    snapshot["events"] = [first, second, unverified]
    import_snapshot(factory, snapshot, allow_synthetic=True)
    replay = import_snapshot(factory, snapshot, allow_synthetic=True)
    assert replay["observations_created"] == 0

    csv_text = "Item,Type,Qty\n" + "\n".join(
        f"{part['name']},{part['kind'].title()},1" for part in snapshot["parts"]
    )
    inventory = client.post("/inventory/import", json={"csv_text": csv_text}).json()["inventory"]
    result = client.post(
        "/recommendations",
        json={
            "inventory": inventory,
            "ruleset": DRAFT_RULESET.id,
            "allow_provisional": True,
        },
    ).json()
    assert result["status"] == "provisional"  # Stage evidence does not certify legality.
    assert result["evidence"]["eligible_events"] == 2
    top = result["lineups"][0]
    assert top["reported_combos"] == 3
    assert top["event_support"] == 4
    assert sorted(combo["event_support"] for combo in top["combos"]) == [1, 1, 2]
    assert {event["wbo_event_id"] for combo in top["combos"] for event in combo["events"]} == {
        100,
        101,
    }

    saved = client.get(f"/recommendations/{result['recommendation_id']}").json()
    assert saved["lineups"] == result["lineups"]
    explanation = client.post(
        "/recommendations/explain",
        json={
            "recommendation_id": result["recommendation_id"],
        },
    ).json()
    assert len(explanation["citations"]) == 2
    assert "4 total combo-event supports" in explanation["text"]


def test_verified_profile_ranks_and_validates_catalog_backed_lineups(client, factory, snapshot):
    snapshot["parts"].append({"kind": "bit", "external_id": 30, "name": "Metal Needle"})
    for part in snapshot["parts"]:
        part["raw"] = {"Name": part["name"], "Lifecycle": "available"}
    import_snapshot(factory, snapshot, allow_synthetic=True)
    csv_text = "Item,Type,Qty\n" + "\n".join(
        f"{part['name']},{part['kind'].title()},1" for part in snapshot["parts"]
    )
    imported = client.post("/inventory/import", json={"csv_text": csv_text}).json()
    request = {"inventory": imported["inventory"]}
    response = client.post("/recommendations", json=request).json()
    assert response["status"] == "ok"
    assert response["rules_profile"]["reviewed_on"] == "2026-12-17"
    assert response["lineups"][0]["event_support"] == 1
    request["combos"] = [combo["part_ids"] for combo in response["lineups"][0]["combos"]]
    assert client.post("/validate", json=request).json()["legal"] is True

    metal_needle = next(part["id"] for part in imported["parts"] if part["name"] == "Metal Needle")
    request["combos"][0][2] = metal_needle
    banned = client.post("/validate", json=request).json()
    assert banned["legal"] is False
    assert any("banned" in error for error in banned["errors"])

    sample = client.get("/inventory/sample").json()["inventory"]
    request["inventory"].extend(sample)
    request["combos"][0][2] = sample[-1]["part_id"]
    unknown = client.post("/validate", json=request).json()
    assert unknown["status"] == "unsupported_configuration"
    assert unknown["legal"] is None


@pytest.mark.parametrize("report_count", [0, 1, 2, 3, 4])
def test_broad_inventory_import_rank_save_explain_and_validate(
    client, factory, broad_snapshot, report_count
):
    complete = report_count == 4
    broad_snapshot["events"][0]["observations"] = broad_snapshot["events"][0]["observations"][
        :report_count
    ]
    if not report_count:
        broad_snapshot["events"][0]["combo_status"] = "absent"
    import_snapshot(factory, broad_snapshot, allow_synthetic=True)
    csv_text = "Item,Type,Qty\n" + "\n".join(
        f"{part['name']},{part['kind'].title()},1" for part in broad_snapshot["parts"]
    )
    imported = client.post("/inventory/import", json={"csv_text": csv_text})
    assert imported.status_code == 200
    inventory = imported.json()["inventory"]
    assert len(inventory) == 54
    response = client.post("/recommendations", json={"inventory": inventory})
    assert response.status_code == 200
    result = response.json()
    assert result["scoring_version"] == "reported-coverage-then-distinct-events-v1"
    assert client.get(f"/recommendations/{result['recommendation_id']}").json() == result
    explanation = client.post(
        "/recommendations/explain", json={"recommendation_id": result["recommendation_id"]}
    ).json()
    if not complete:
        assert result["search_space"]["strategy"] == "exact_full_candidates"
        assert [deck["reported_combos"] for deck in result["lineups"]] == (
            [3, 2, 2] if report_count == 3 else [report_count] * 3
        )
    assert result["status"] == "ok"
    assert result["candidate_count"] == 5832
    assert result["search_space"]["searched_candidates"] == (4 if complete else 5832)
    assert len(result["lineups"]) == 3
    assert f"{min(report_count, 3)} total combo-event supports" in explanation["text"]
    assert len(explanation["citations"]) == int(report_count > 0)
    for deck in result["lineups"]:
        assert deck["reported_combos"] == deck["event_support"]
        validated = client.post(
            "/validate",
            json={"inventory": inventory, "combos": [c["part_ids"] for c in deck["combos"]]},
        )
        assert validated.status_code == 200
        assert validated.json()["legal"] is True
