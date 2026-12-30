import json
import re

import pytest
from fastapi.testclient import TestClient

from app.frontend import DIST
from app.hosted import create_hosted_app
from app.main import create_app


@pytest.mark.parametrize("hosted", [False, True])
def test_preview_picks_up_rebuilt_assets(hosted, hosted_environment, monkeypatch, tmp_path):
    monkeypatch.setattr("app.frontend.DIST", tmp_path)
    if not hosted:
        monkeypatch.setenv("DATABASE_URL", "sqlite://")
    factory = create_hosted_app if hosted else create_app
    origin = hosted_environment if hosted else "http://testserver"
    (tmp_path / ".vite").mkdir()
    (tmp_path / "assets").mkdir()
    for revision in ("one", "two"):
        script = f"assets/index-{revision}.js"
        css = f"assets/index-{revision}.css"
        manifest = {
            "index.html": {"isEntry": True, "file": script, "css": [css], "imports": ["shared"]},
            "shared": {"file": "assets/shared.js", "css": ["assets/shared.css"]},
        }
        (tmp_path / ".vite/manifest.json").write_text(json.dumps(manifest))
        for path in (script, css, "assets/shared.js", "assets/shared.css"):
            (tmp_path / path).write_text(revision)
        with TestClient(factory(preview=True), base_url=origin) as client:
            page = client.get("/preview").text
            for path in (script, css, "assets/shared.css"):
                assert f'"/preview/{path}"' in page
                assert client.get(f"/preview/{path}").text == revision
            if revision == "two":
                assert client.get("/preview/assets/index-one.js").status_code == 404


@pytest.mark.parametrize("hosted", [False, True])
def test_preview_is_opt_in(hosted, hosted_environment, monkeypatch):
    if not hosted:
        monkeypatch.setenv("DATABASE_URL", "sqlite://")
    else:
        monkeypatch.setenv("FIREBASE_WEB_API_KEY", "fixture-key")
        monkeypatch.setenv("FIREBASE_WEB_APP_ID", "fixture-app")
    factory = create_hosted_app if hosted else create_app
    origin = hosted_environment if hosted else "http://testserver"
    with TestClient(factory(), base_url=origin) as client:
        assert client.get("/preview").status_code == 404
    if not (DIST / ".vite/manifest.json").exists():
        pytest.skip("Build frontend first")
    with TestClient(factory(preview=True), base_url=origin) as client:
        legacy = client.get("/").text
        assert "/static/app.js" in legacy
        assert 'id="root"' not in legacy
        preview = client.get("/preview").text
        assert preview.count('id="root"') == 1
        assert 'rel="icon" type="image/svg+xml" href="/static/mark.svg"' in preview
        icon = client.get("/static/mark.svg")
        assert icon.headers["content-type"] == "image/svg+xml"
        assert b'viewBox="0 0 228 228"' in icon.content
        assert "/static/app.js" not in preview
        for name in ("rules-config", "draft-rules-config", "firebase-config"):
            pattern = f'<script id="{name}"[^>]*>(.*?)</script>'
            assert re.findall(pattern, legacy) == re.findall(pattern, preview)
        assert ("data-hosted" in preview) == hosted
        assert "dummy credentials" not in preview
        assert "data-lan-sync" not in preview
        assert client.get("/preview/.vite/manifest.json").status_code == 404
        assert client.get("/preview/assets/missing.js").status_code == 404
        for name in ("Inter", "Barlow"):
            assert "SIL OPEN FONT LICENSE" in (DIST / "licenses" / f"{name}.txt").read_text()
        css = client.get(re.search(r'href="(/preview/[^"]+\.css)"', preview)[1]).text
        fonts = re.findall(r"url\(\.?/?([^()]+\.woff2)\)", css)
        assert len(fonts) == 2
        for font in fonts:
            response = client.get(f"/preview/assets/{font}")
            assert response.content.startswith(b"wOF2")
