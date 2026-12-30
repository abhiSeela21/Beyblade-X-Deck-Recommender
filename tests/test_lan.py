from fastapi.testclient import TestClient

from app.lan import LanApplication
from app.main import create_app


def test_lan_entry_point_allows_only_home_network_and_selected_routes(factory):
    app = LanApplication(create_app(factory), "192.168.1.95", "192.168.1.0/24")
    base = "https://192.168.1.95:8443"
    client = TestClient(app, base_url=base, client=("192.168.1.42", 50000))
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/theme.js").status_code == 200
    assert client.get("/api/meta/blades").status_code == 200
    assert client.get("/api/account/session").json() == {"username": None}
    assert client.get("/api/account/inventory").status_code == 401
    for path in (
        "/docs",
        "/openapi.json",
        "/recommendations/known",
        "/health",
        "/inventory/sample",
        "/static/server.key",
    ):
        assert client.get(path).status_code == 404
    for path in ("/inventory/import", "/recommendations", "/recommendations/explain", "/validate"):
        assert client.post(path, json={}).status_code == 404
    outside = TestClient(app, base_url=base, client=("192.168.2.42", 50000))
    assert outside.get("/").status_code == 403
    assert client.get("/", headers={"host": "other.test"}).status_code == 403
    assert client.get("http://192.168.1.95:8443/").status_code == 403


def test_lan_bonjour_host_keeps_exact_scheme_port_and_subnet_checks(factory):
    app = LanApplication(
        create_app(factory),
        "192.168.1.103",
        "192.168.1.0/24",
        port=8444,
        hostname="Deck-Mac.local",
    )
    client = TestClient(app, base_url="https://deck-mac.local:8444", client=("192.168.1.42", 50000))
    assert client.get("/").status_code == 200
    for host in ("deck-mac.local", "192.168.1.103:8444", "other.local:8444"):
        assert client.get("/", headers={"host": host}).status_code == 403
