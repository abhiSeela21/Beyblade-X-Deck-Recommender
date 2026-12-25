import pytest
from fastapi.testclient import TestClient

from app.hosted import create_hosted_app

ORIGIN = "https://deck-scout.example"
DATABASE = (
    "postgresql+psycopg://deck_scout_runtime:fixture@ep-fixture-pooler.region.aws.neon.tech/scout"
    "?sslmode=verify-full&sslrootcert=system"
)


def test_hosted_pool_is_lazy_bounded_and_disposed(hosted_environment, monkeypatch):
    def unexpected_connection(*args, **kwargs):
        pytest.fail("Hosted startup and health must not open a database connection")

    monkeypatch.setattr("psycopg.connect", unexpected_connection)
    app = create_hosted_app()
    with TestClient(app, base_url=ORIGIN) as client:
        engine = app.state.database_engine
        pool = engine.pool
        assert pool.size() == 2
        assert pool.timeout() == 5
        assert pool.checkedout() == 0
        assert client.get("/health").status_code == 200
    assert engine.pool is not pool


def test_only_approved_routes_are_registered(hosted_environment, monkeypatch):
    app = create_hosted_app()
    routes = {}
    for route in app.routes:
        routes.setdefault(route.path, set()).update(route.methods)
    assert routes == {
        "/": {"GET"},
        "/health": {"GET", "HEAD"},
        "/static/style.css": {"GET", "HEAD"},
        "/static/mark.svg": {"GET", "HEAD"},
        "/static/app.js": {"GET", "HEAD"},
        "/api/meta/blades": {"GET"},
        "/api/meta/blades/{part_id}": {"GET"},
        "/api/meta/combos": {"GET"},
        "/api/meta/parts": {"GET"},
        "/api/guest/parts": {"GET"},
        "/api/guest/evidence": {"GET"},
        "/api/guest/csv-preview": {"POST"},
        "/api/guest/validate": {"POST"},
        "/api/guest/recommendations": {"POST"},
        "/api/guest/recommendations/explain": {"POST"},
        "/api/account/csrf": {"POST"},
        "/api/account/session": {"GET", "POST"},
        "/api/account/logout": {"POST"},
        "/api/account/inventory": {"GET", "PUT"},
        "/api/account/inventory/export": {"GET"},
        "/api/account/inventory/preview": {"POST"},
        "/api/account/inventory/{part_id}": {"PATCH"},
    }
    with TestClient(app, base_url=ORIGIN.replace("https", "http")) as client:
        assert client.get("/health").json() == {"status": "ok"}
        home = client.get("/")
        assert home.status_code == 200
        assert "Build from" in home.text
        assert "fixture" not in home.text
        monkeypatch.setenv("FIREBASE_WEB_API_KEY", "public-web-key")
        monkeypatch.setenv("FIREBASE_WEB_APP_ID", "public-web-app")
        configured = client.get("/").text
        assert "public-web-key" in configured
        assert "public-web-app" in configured
        assert "fixture@example.test" not in configured
        assert "dummy credentials" not in configured
        assert client.get("/static/style.css").status_code == 200
        assert client.head("/static/mark.svg").status_code == 200
        assert client.post("/health").status_code == 405
        assert client.get("/health/").status_code == 404
        for path in (
            "/docs",
            "/redoc",
            "/openapi.json",
            "/parts",
            "/events",
            "/tournaments",
            "/evidence",
            "/inventory/sample",
            "/tournaments/1",
            "/recommendations/1",
            "/static/other.js",
        ):
            assert client.get(path).status_code == 404, path
        for path in (
            "/api/account/login",
            "/api/account/register",
            "/api/account/suspend",
            "/inventory/import",
            "/recommendations",
            "/recommendations/explain",
            "/validate",
            "/api/account/recommendations",
        ):
            assert client.post(path).status_code == 404, path
        assert client.get("/api/account/inventory").status_code == 401
        assert client.post("/api/account/inventory/csv-preview").status_code == 405
        assert client.get("/api/account/session").status_code == 401
        assert client.post("/api/account/session").status_code == 403
        assert client.post("/api/account/logout").status_code == 401
        assert client.get("/health", headers={"Host": "example.invalid"}).status_code == 400
        assert (
            client.get(
                "/health",
                headers=[
                    ("Host", "deck-scout.example"),
                    ("Host", "example.invalid"),
                ],
            ).status_code
            == 400
        )


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("DECK_SCOUT_PUBLIC_ORIGIN", None, "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DECK_SCOUT_PUBLIC_ORIGIN", "http://deck-scout.example", "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DECK_SCOUT_PUBLIC_ORIGIN", ORIGIN + "/x", "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DATABASE_URL", None, "DATABASE_URL"),
        ("DATABASE_URL", "postgresql+psycopg://test:fixture@localhost/test", "DATABASE_URL"),
        ("DATABASE_URL", DATABASE.replace("-pooler", ""), "DATABASE_URL"),
        (
            "DATABASE_URL",
            DATABASE.replace("deck_scout_runtime", "deck_scout_owner"),
            "DATABASE_URL",
        ),
        ("DATABASE_URL", DATABASE + "&channel_binding=disable", "DATABASE_URL"),
        ("DATABASE_URL", DATABASE.replace("verify-full", "require"), "DATABASE_URL"),
        ("DATABASE_URL", DATABASE + "&host=localhost", "DATABASE_URL"),
        ("FIREBASE_PROJECT_ID", "other-project", "must match FIREBASE_PROJECT_ID"),
        ("FIREBASE_ADMIN_CREDENTIALS_FILE", None, "FIREBASE_ADMIN_CREDENTIALS_FILE"),
        ("FIREBASE_ADMIN_CREDENTIALS_FILE", "/missing/scout.json", "must be readable JSON"),
    ],
)
def test_hosted_configuration_fails_closed(hosted_environment, monkeypatch, name, value, message):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=message) as error:
        create_hosted_app()
    assert "fixture" not in str(error.value)
