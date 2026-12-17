from collections import Counter

from fastapi.testclient import TestClient

from app.domain.models import RULESET
from app.imports.snapshot import import_snapshot
from app.main import create_app
from app.repository import application_parts, parts_list


def test_simple_inventory_rank_save_validate_and_preserve_legacy(factory, simple_snapshot):
    import_snapshot(factory, simple_snapshot, allow_synthetic=True)
    with factory() as session:
        old = {p.name: p for p in parts_list(session)}
        current = {p.name: p for p in application_parts(session)}
        assert old["ClockMirage"].configuration == old["9-65"].configuration == "unknown"
        assert current["ClockMirage"].configuration == "simple_only"
        assert current["9-65"].configuration == "simple"
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{'Mirage Clock' if p['name'] == 'ClockMirage' else p['name']},{p['kind']},1"
        for p in simple_snapshot["parts"]
    )
    with TestClient(create_app(factory)) as client:
        imported = client.post("/inventory/import", json={"csv_text": csv})
        assert imported.status_code == 200
        data = imported.json()
        inventory = data["inventory"]
        lookup = {(p["kind"], p["name"]): p["id"] for p in data["parts"]}
        result = client.post("/recommendations", json={"inventory": inventory}).json()
        assert result["status"] == "ok"
        assert len(result["lineups"]) == 3
        assert result["lineups"][0]["reported_combos"] == 3
        assert result["lineups"][0]["event_support"] == 3
        assert result["scoring_version"] == "reported-coverage-then-distinct-events-v1"
        for deck in result["lineups"]:
            ids = [c["part_ids"] for c in deck["combos"]]
            counts = Counter(pid for key in ids for pid in key)
            assert all(n == 1 for n in counts.values())
            assert (
                client.post("/validate", json={"inventory": inventory, "combos": ids}).json()[
                    "legal"
                ]
                is True
            )
        top = [c["part_ids"] for c in result["lineups"][0]["combos"]]
        clock = lookup["blade", "ClockMirage"]
        simple = lookup["ratchet", "9-65"]
        assert any(clock in key and simple in key for key in top)
        assert client.get("/recommendations/" + result["recommendation_id"]).json() == result
        explanation = client.post(
            "/recommendations/explain", json={"recommendation_id": result["recommendation_id"]}
        ).json()
        assert len(explanation["citations"]) == 1
        regular = [lookup["blade", "Test blade 1"], simple, lookup["bit", "Test bit 1"]]
        others = [key for key in top if clock not in key]
        assert (
            client.post(
                "/validate", json={"inventory": inventory, "combos": [regular, *others]}
            ).json()["legal"]
            is True
        )
        for invalid in (
            [clock, lookup["ratchet", "Test ratchet 1"], lookup["bit", "Test bit 1"]],
            [clock, lookup["bit", "Operate"]],
        ):
            rejected = client.post(
                "/validate", json={"inventory": inventory, "combos": [invalid, *others]}
            ).json()
            assert rejected["legal"] is False
            assert any("Simple" in e for e in rejected["errors"])
        without = [i for i in inventory if i["part_id"] != simple]
        no_simple = client.post("/recommendations", json={"inventory": without}).json()
        assert all(clock not in c["part_ids"] for d in no_simple["lineups"] for c in d["combos"])
        legacy = client.post(
            "/recommendations", json={"inventory": inventory, "ruleset": RULESET.id}
        ).json()
        assert all(
            clock not in c["part_ids"] and simple not in c["part_ids"]
            for d in legacy["lineups"]
            for c in d["combos"]
        )
