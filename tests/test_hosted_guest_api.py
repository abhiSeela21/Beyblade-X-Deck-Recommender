"""Guest API requests may read only the synthetic public catalog and evidence."""

from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.db import (
    HostedOwner,
    HostedProject,
    HostedSession,
    LocalAccount,
    RecommendationRecord,
    utcnow,
)
from app.hosted_sessions import COOKIE, token_hash

pytestmark = pytest.mark.parametrize("factory", ["postgres"], indirect=True)


def test_stateless_guest_operations_and_private_isolation(guest_app, hosted_environment, factory):
    with factory.begin() as session:
        session.add(HostedProject(project_id="deck-scout-fixture", registration_open=True))
        session.add(LocalAccount(username="fixture-private", password_hash="fixture"))
        session.add(
            RecommendationRecord(id="saved", inputs={}, output={"private": "fixture-private"})
        )
    with factory.begin() as session:
        owner = HostedOwner(project_id="deck-scout-fixture", uid="fixture-private")
        session.add(owner)
        session.flush()
        session.add(
            HostedSession(
                owner_id=owner.id,
                token_hash=token_hash("fixture-device"),
                csrf_token="fixture-private",
                expires_at=utcnow() + timedelta(days=1),
            )
        )

    def check_sql(conn, cursor, statement, parameters, context, executemany):
        if "hosted_traffic" in statement:
            assert all(name not in statement for name in ("hosted_owners", "hosted_sessions"))
            return
        assert statement.startswith("SELECT")
        assert all(
            name not in statement
            for name in (
                "local_accounts",
                "local_sessions",
                "hosted_",
                "recommendations",
                "import_runs",
            )
        )

    engine = factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", check_sql)
    try:
        with TestClient(
            guest_app, base_url=hosted_environment, headers={"origin": hosted_environment}
        ) as client:
            assert client.get("/api/account/session").status_code == 401
            assert client.get("/recommendations/saved").status_code == 404
            assert client.get("/api/account/inventory").status_code == 401
            assert (
                client.put("/api/account/inventory", json={"version": 0, "rows": []}).status_code
                == 401
            )
            assert (
                client.patch(
                    "/api/account/inventory/1", json={"row_version": 0, "quantity": 1}
                ).status_code
                == 401
            )
            parts = client.get("/api/guest/parts").json()["parts"]
            assert len(parts) == 9
            assert client.get("/api/guest/evidence").json()["eligible_events"] == 1
            blade = next(p["id"] for p in parts if p["kind"] == "blade")
            for path in (
                "/api/meta/blades",
                f"/api/meta/blades/{blade}",
                f"/api/meta/combos?part_id={blade}",
                "/api/meta/parts",
            ):
                response = client.get(path)
                assert response.status_code == 200
                assert "fixture-private" not in response.text
            csv = "Item,Type,Qty\nFirst blade,Blade,2\nUnknown,Bit,1"
            preview = client.post("/api/guest/csv-preview", json={"csv_text": csv})
            assert [row["part_id"] for row in preview.json()["rows"]] == [blade, None]
            collision = client.post(
                "/api/guest/csv-preview", json={"csv_text": csv + "\nTest blade 1,Blade,1"}
            )
            assert all(row["part_id"] is None for row in collision.json()["rows"])
            assert client.get("/api/guest/parts").json()["parts"] == parts
            payload = {"inventory": [{"part_id": p["id"], "quantity": 1} for p in parts]}
            response = client.post("/api/guest/recommendations", json=payload)
            assert response.headers["cache-control"] == "no-store"
            result = response.json()
            assert "recommendation_id" not in result
            assert "fixture-private" not in response.text
            assert len(result["lineups"]) == 3
            assert result["lineups"][0]["reported_combos"] == 3
            for deck in result["lineups"]:
                combos = [c["part_ids"] for c in deck["combos"]]
                counts = Counter(pid for combo in combos for pid in combo)
                assert counts == {p["id"]: 1 for p in parts}
                valid = client.post("/api/guest/validate", json={**payload, "combos": combos})
                assert valid.json()["legal"] is True
            assert (
                client.post("/api/guest/validate", json={"inventory": [], "combos": combos}).json()[
                    "legal"
                ]
                is False
            )
            explanation = client.post("/api/guest/recommendations/explain", json=payload).json()
            assert explanation == result["explanation"]
            assert len(explanation["citations"]) == 1
            assert (
                client.post(
                    "/api/guest/recommendations/explain", json={"recommendation_id": "saved"}
                ).status_code
                == 422
            )
            client.cookies.set(COOKIE, "fixture-device")
            assert client.post("/api/guest/recommendations", json=payload).json() == result
            assert (
                client.post(
                    "/api/guest/recommendations", json={**payload, "owner_id": 1}
                ).status_code
                == 422
            )
    finally:
        event.remove(engine, "before_cursor_execute", check_sql)
    with factory() as session:
        assert session.scalars(select(RecommendationRecord.id)).all() == ["saved"]
        assert session.scalars(select(HostedSession.csrf_token)).all() == ["fixture-private"]
