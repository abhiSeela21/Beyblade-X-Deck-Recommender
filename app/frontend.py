"""Opt-in local preview of the compiled frontend."""

import json
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def register_preview(app, templates, context):
    manifest = json.loads((DIST / ".vite/manifest.json").read_text())
    entry = manifest["index.html"]
    assets = {entry["file"], *entry.get("css", []), *entry.get("assets", [])}

    @app.get("/preview", include_in_schema=False)
    def preview(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="preview.html",
            context={**context(), "entry": entry},
        )

    @app.api_route("/preview/{asset:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def preview_asset(asset: str):
        if asset not in assets:
            raise HTTPException(404)
        return FileResponse(DIST / asset)
