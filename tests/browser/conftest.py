"""Real HTTP/browser checks with synthetic evidence and a fresh database per test."""

import os
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.accounts import password_hash
from app.db import Base, LocalAccount
from app.domain.inventory import read_inventory
from app.imports.snapshot import import_snapshot
from app.main import SAMPLE, create_app
from app.repository import import_inventory

LOCAL_BROWSERS = Path(__file__).resolve().parents[2] / "data/local/playwright-browsers"
if LOCAL_BROWSERS.exists():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(LOCAL_BROWSERS))


@pytest.fixture
def browser_app(tmp_path, snapshot, request):
    preview_accounts = getattr(request, "param", "") == "preview_accounts"
    assemblies = getattr(request, "param", "") in {"assemblies", "simple"}
    if assemblies:
        snapshot = request.getfixturevalue(
            "simple_snapshot" if request.param == "simple" else "assembly_snapshot"
        )
    broad = getattr(request, "param", "") in {"broad", "broad_sparse"}
    if broad:
        snapshot = request.getfixturevalue("broad_snapshot")
        if request.param == "broad_sparse":
            snapshot["events"][0]["observations"].pop()
    engine = create_engine(
        f"sqlite:///{tmp_path / 'browser.sqlite'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as session:
        import_inventory(session, read_inventory(SAMPLE.read_text()))
        if getattr(request, "param", "") == "accounts" or preview_accounts:
            session.add(
                LocalAccount(
                    username="browser-owner", password_hash=password_hash("fixture password")
                )
            )
    for part in snapshot["parts"]:
        part.setdefault("raw", {}).update({"Name": part["name"], "Lifecycle": "available"})
    template = snapshot["events"][0]["observations"][0]
    if not assemblies:
        snapshot["events"][0]["observations"] = [
            {
                **template,
                "source_row_id": str(number),
                "parts": {kind: number for kind in ("blade", "ratchet", "bit")},
            }
            for number in range(1, (len(snapshot["events"][0]["observations"]) if broad else 3) + 1)
        ]
    import_snapshot(factory, snapshot, allow_synthetic=True)
    preview = getattr(request, "param", "") == "preview" or preview_accounts
    server = uvicorn.Server(uvicorn.Config(create_app(factory, preview=preview), log_level="error"))
    # Bind before starting the thread so another process cannot steal the selected port.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert server.started, "Isolated browser application did not start."
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            engine.dispose()
            assert not thread.is_alive(), "Isolated browser application did not stop."


@pytest.fixture
def inventory_csv():
    return "Item,Type,Qty\n" + "\n".join(
        f"Test {kind} {number},{kind.title()},1"
        for kind in ("blade", "ratchet", "bit")
        for number in range(1, 4)
    )


@pytest.fixture(autouse=True)
def browser_safety_and_console(request):
    if "browser" not in request.node.keywords:
        yield
        return
    page = request.getfixturevalue("page")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # All browser tests stay local, including future changes that add external assets.
    page.route("https://**/*", lambda route: route.abort())
    yield
    assert not errors, f"Uncaught browser errors: {errors}"
