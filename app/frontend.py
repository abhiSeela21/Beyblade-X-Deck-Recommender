"""Opt-in local preview of the compiled frontend."""

import json
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def load_bundle():
    """Resolve the HTML entry and its dependent chunks once per application start."""
    manifest = json.loads((DIST / ".vite/manifest.json").read_text(encoding="utf-8"))
    entry = manifest["index.html"]
    if not entry.get("isEntry"):
        raise ValueError("Missing Vite entry for index.html")
    styles = []
    assets = set()
    visited = set()

    def collect(key, initial):
        if key in visited:
            return
        visited.add(key)
        chunk = manifest[key]
        assets.add(chunk["file"])
        assets.update(chunk.get("assets", []))
        assets.update(chunk.get("css", []))
        if initial:
            styles.extend(chunk.get("css", []))
        for dependency in chunk.get("imports", []):
            collect(dependency, initial)
        for dependency in chunk.get("dynamicImports", []):
            collect(dependency, False)

    collect("index.html", True)
    return {"file": entry["file"], "css": list(dict.fromkeys(styles))}, assets


def register_preview(app, templates, context):
    entry, assets = load_bundle()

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
