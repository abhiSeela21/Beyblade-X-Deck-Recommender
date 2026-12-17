from fastapi.testclient import TestClient

from app.domain.assemblies import ASSEMBLY_RULESET
from app.domain.models import RULESET
from app.imports.snapshot import import_snapshot
from app.main import create_app
from app.repository import load_evidence


def test_mixed_build_import_evidence_ranking_validation_and_saved_results(
    factory, assembly_snapshot
):
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    with factory() as session:
        frozen = load_evidence(session)
        live = load_evidence(session, include_assemblies=True)
        assert len(frozen.eligible) == 1
        assert len(live.eligible) == 4
        assert sorted(map(len, live.eligible)) == [2, 3, 5, 6]
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},{2 if p['kind'] == 'lockChip' else 1}"
        for p in assembly_snapshot["parts"]
    )
    with TestClient(create_app(factory)) as client:
        imported = client.post("/inventory/import", json={"csv_text": csv})
        assert imported.status_code == 200
        data = imported.json()
        inventory = data["inventory"]
        parts = {p["id"]: p for p in data["parts"]}
        assert all(p["assembly_supported"] for p in parts.values())
        request = {"inventory": inventory}
        result = client.post("/recommendations", json=request).json()
        assert result["status"] == "ok"
        assert result["ruleset"] == ASSEMBLY_RULESET.id
        assert result["scoring_version"] == "reported-coverage-then-distinct-events-v1"
        top = result["lineups"][0]
        assert top["reported_combos"] == 3
        assert top["event_support"] == 4
        assert sorted(len(c["part_ids"]) for c in top["combos"]) == [2, 5, 6]
        for deck in result["lineups"]:
            response = client.post(
                "/validate", json={**request, "combos": [c["part_ids"] for c in deck["combos"]]}
            )
            assert response.json()["legal"] is True
        saved = client.get("/recommendations/" + result["recommendation_id"]).json()
        assert saved == result
        explanation = client.post(
            "/recommendations/explain", json={"recommendation_id": result["recommendation_id"]}
        ).json()
        assert len(explanation["citations"]) == 2
        chip = next(
            p["id"] for p in parts.values() if p["kind"] == "lockChip" and p["name"] == "Dran"
        )
        reduced = [{**i, "quantity": 1} if i["part_id"] == chip else i for i in inventory]
        invalid = client.post(
            "/validate",
            json={"inventory": reduced, "combos": [c["part_ids"] for c in top["combos"]]},
        ).json()
        assert invalid["legal"] is False
        assert any("inventory" in e for e in invalid["errors"])
        other = client.post("/recommendations", json={"inventory": reduced}).json()
        assert other["status"] == "ok"
        assert other["lineups"][0]["event_support"] == 3
        legacy = client.post("/recommendations", json={**request, "ruleset": RULESET.id}).json()
        assert not legacy["lineups"]


def test_invalid_extra_ratchet_and_incomplete_cx_rejected(factory, assembly_snapshot):
    import_snapshot(factory, assembly_snapshot, allow_synthetic=True)
    with TestClient(create_app(factory)) as client:
        catalog = client.get("/parts").json()["parts"]
        lookup = {(p["kind"], p["name"]): p["id"] for p in catalog}
        inventory = [{"part_id": p["id"], "quantity": 3} for p in catalog]
        integrated = [lookup["blade", "BulletGriffon"], lookup["bit", "Test bit 2"]]
        ratchet = lookup["ratchet", "Test ratchet 1"]
        regular = [lookup["blade", "Test blade 1"], ratchet, lookup["bit", "Test bit 1"]]
        cx = [
            lookup["blade", "Brave"],
            lookup["lockChip", "Dran"],
            lookup["assistBlade", "Slash"],
            lookup["ratchet", "Test ratchet 2"],
            lookup["bit", "Test bit 3"],
        ]
        assert (
            client.post(
                "/validate", json={"inventory": inventory, "combos": [integrated, regular, cx]}
            ).json()["legal"]
            is True
        )
        for wrong in ([*integrated, ratchet], cx[1:]):
            combos = [wrong, regular, cx] if wrong != cx[1:] else [integrated, regular, wrong]
            result = client.post("/validate", json={"inventory": inventory, "combos": combos})
            assert result.status_code == 200
            assert result.json()["legal"] is False
