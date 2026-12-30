"""Two independent Chromium devices, synthetic Firebase and real hosted HTTP handlers."""

import json
import time
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect

from app.hosted_traffic import LIMITS
from scripts.hosted_session_admin import open_registration
from tests.browser.test_hosted_guest import preview_csv
from tests.browser.test_layout import assert_no_overflow, assert_readable

pytestmark = [pytest.mark.browser, pytest.mark.parametrize("factory", ["postgres"], indirect=True)]

APP = """
export function initializeApp(config) {
  if (config.projectId !== "deck-scout-fixture") throw Error("project");
  return {};
}
export function deleteApp() { window.deleted = true; }
"""
AUTH = """
export const inMemoryPersistence = {}, browserPopupRedirectResolver = {};
export function initializeAuth(app, options) {
  if (options.persistence !== inMemoryPersistence) throw Error("persistence");
  return {};
}
export class GoogleAuthProvider {
  setCustomParameters(options) {
    if (options.prompt !== "select_account") throw Error("chooser");
  }
}
export function signInWithPopup(auth, provider) {
  if (!(provider instanceof GoogleAuthProvider)) throw Error("provider");
  window.active = true;
  return { user: { getIdToken: () => window.syntheticUid } };
}
export function signOut() { window.active = false; }
"""


def claims(uid):
    now = int(time.time())
    return {
        "aud": "deck-scout-fixture",
        "iss": "https://securetoken.google.com/deck-scout-fixture",
        "uid": uid,
        "sub": uid,
        "iat": now,
        "auth_time": now,
        "exp": now + 3600,
        "firebase": {"sign_in_provider": "google.com"},
    }


@pytest.fixture
def devices(page, browser, guest_app, factory, hosted_environment, monkeypatch):
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "fixture-key")
    monkeypatch.setenv("FIREBASE_WEB_APP_ID", "fixture-app")
    with factory.begin() as session:
        open_registration(session, project_id="deck-scout-fixture")
    page.set_viewport_size({"width": 375, "height": 900})
    other = browser.new_context(viewport={"width": 1440, "height": 900})
    second = other.new_page()
    errors = []
    second.on("pageerror", lambda error: errors.append(str(error)))
    calls = []
    drop = []
    with TestClient(guest_app, base_url=hosted_environment) as client:
        client.app.state.verify_id_token = claims
        client.app.state.capture_deletion = lambda owner, timestamp: None

        def serve(route):
            request = route.request
            path = urlsplit(request.url).path
            if request.url.startswith("https://www.gstatic.com/firebasejs/"):
                route.fulfill(
                    content_type="text/javascript",
                    headers={"Access-Control-Allow-Origin": "*"},
                    body=APP if path.endswith("/firebase-app.js") else AUTH,
                )
                return
            if not request.url.startswith(hosted_environment + "/"):
                route.abort()
                return
            client.cookies.clear()
            response = client.request(
                request.method,
                request.url,
                headers=request.all_headers(),
                content=request.post_data_buffer,
            )
            if path.startswith("/api/account/inventory") or path == "/api/account":
                calls.append(request.method)
                if drop and request.method == drop[0]:
                    assert response.status_code == 200
                    drop.pop()
                    route.abort()
                    return
            headers = dict(response.headers)
            if "set-cookie" in headers:
                headers["set-cookie"] = "\n".join(response.headers.get_list("set-cookie"))
            route.fulfill(status=response.status_code, headers=headers, body=response.content)

        def click(device, name):
            device.locator("#" + name).click()

        def login(device, uid):
            device.evaluate("uid => window.syntheticUid = uid", uid)
            click(device, "google-login")
            expect(device.locator("#account-name")).to_be_visible()
            expect(device.locator("#account-controls")).not_to_have_attribute("disabled", "")
            assert device.evaluate("window.active === false && window.deleted")

        for device in (page, second):
            device.route("**/*", serve)
            device.goto(hosted_environment)
            expect(device.locator("#google-login")).to_be_enabled()
        yield page, second, login, click, calls, drop
        assert not errors
    other.close()


def test_sync(devices):
    page, second, login, click, calls, drop = devices

    def quantity(device, number):
        return device.get_by_label(f"Test blade {number} quantity")

    def edit(device, number, value):
        field = quantity(device, number)
        field.fill(str(value))
        field.press("Tab")

    def check(device, number, value):
        expect(quantity(device, number)).to_have_value(str(value))

    preview_csv(page, "Item,Type,Qty\nTest blade 1,Blade,2\nTest blade 2,Blade,3")
    click(page, "apply-backup")
    guest = page.evaluate("JSON.stringify(localStorage)")
    login(page, "owner-a")
    assert_no_overflow(page)
    click(page, "compare-keep")
    page.locator("#owned-only").uncheck()
    check(page, 1, 0)
    assert "PUT" not in calls
    click(page, "account-copy")
    click(page, "compare-replace")
    page.locator("#compare-rows select").last.select_option("account")
    click(page, "compare-save")
    check(page, 1, 2)
    login(second, "owner-a")
    check(second, 1, 2)
    second.locator("#owned-only").uncheck()
    check(second, 2, 0)
    edit(second, 2, 4)
    check(second, 2, 4)
    edit(page, 1, 5)
    check(page, 1, 5)
    check(page, 2, 4)
    edit(second, 1, 6)
    expect(second.locator("#account-conflict")).to_be_visible()
    click(second, "account-keep-server")
    check(second, 1, 5)
    edit(page, 1, 7)
    check(page, 1, 7)
    edit(second, 1, 8)
    click(second, "account-keep-mine")
    check(second, 1, 8)
    drop.append("PATCH")
    edit(second, 1, 9)
    expect(second.locator("#account-retry")).to_be_visible()
    calls.clear()
    click(second, "account-retry")
    check(second, 1, 9)
    assert calls == ["GET"]
    click(page, "account-copy")
    click(page, "compare-replace")
    click(page, "compare-save")
    expect(page.locator("#account-sync-status")).to_contain_text("Another device")
    check(page, 1, 9)
    click(page, "account-copy")
    click(page, "compare-replace")
    drop.append("PUT")
    click(page, "compare-save")
    expect(page.locator("#account-sync-status")).to_contain_text("Replacement unconfirmed")
    expect(page.locator("#account-copy")).to_be_disabled()
    click(page, "account-reload")
    check(page, 1, 2)
    second.reload()
    check(second, 2, 3)
    click(second, "account-logout")
    login(second, "owner-b")
    check(second, 1, 0)
    edit(second, 1, 4)
    check(second, 1, 4)
    click(page, "account-reload")
    check(page, 1, 2)
    click(page, "account-logout")
    expect(page.locator("#account-rows")).to_be_empty()
    expect(page.locator("#account-name")).to_be_empty()
    assert page.evaluate("JSON.stringify(localStorage)") == guest
    assert page.evaluate("sessionStorage.length") == 0
    assert not page.context.cookies()
    check(page, 2, 3)
    click(second, "account-logout")
    check(second, 1, 0)
    login(second, "owner-a")
    check(second, 1, 2)
    assert second.evaluate("localStorage.length") == 0


def test_retry_preserves_pending_quantity(devices, monkeypatch):
    page, second, login, click, calls, _ = devices
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    monkeypatch.setitem(LIMITS, "edits", (1, 2))
    login(page, "retry-owner")
    login(second, "retry-owner")
    field = page.get_by_label("Test blade 1 quantity")
    field.fill("2")
    field.press("Tab")
    expect(field).to_have_value("2")
    field.fill("7")
    field.press("Tab")
    expect(page.locator("#account-sync-status")).to_contain_text("× 7 pending")
    expect(page.locator("#account-sync-status")).to_contain_text("55 seconds")
    expect(page.locator("#account-retry")).to_be_visible()
    expect(page.locator("#build-button")).to_be_disabled()
    click(second, "account-reload")
    expect(second.get_by_label("Test blade 1 quantity")).to_have_value("2")
    calls.clear()
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1260)
    click(page, "account-retry")
    expect(field).to_have_value("7")
    expect(page.locator("#account-retry")).to_be_hidden()
    assert calls == ["GET", "PATCH"]
    click(second, "account-reload")
    expect(second.get_by_label("Test blade 1 quantity")).to_have_value("7")


def test_retry_keeps_reviewed_backup(devices, monkeypatch):
    page, _, login, click, _, _ = devices
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    monkeypatch.setitem(LIMITS, "edits", (1, 2))
    login(page, "backup-retry")
    field = page.get_by_label("Test blade 1 quantity")
    field.fill("2")
    field.press("Tab")
    expect(field).to_have_value("2")
    backup = {
        "format": "deck-scout-account-inventory",
        "version": 1,
        "rows": [{"kind": "blade", "name": "Test blade 1", "quantity": 5}],
    }
    page.locator("#account-file").set_input_files(
        {
            "name": "account.json",
            "mimeType": "application/json",
            "buffer": json.dumps(backup).encode(),
        }
    )
    click(page, "apply-backup")
    expect(page.locator("#backup-status")).to_contain_text("55 seconds")
    expect(page.locator("#backup-review")).to_be_visible()
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1260)
    click(page, "apply-backup")
    expect(page.locator("#backup-review")).to_be_hidden()
    expect(field).to_have_value("5")


def test_information_pages(devices):
    page, second, *_ = devices
    for device in (page, second):
        for title in ("Privacy", "Support", "Sources"):
            device.get_by_role("link", name=title, exact=True).first.click()
            expect(device.get_by_role("heading", name=title, exact=True)).to_be_visible()
            assert_no_overflow(device)
        device.get_by_role("link", name="Return to Deck Scout").click()
        expect(device.locator("#google-login")).to_be_enabled()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_account_deletion_contrast(devices, scheme):
    page, _, login, click, calls, _ = devices
    page.emulate_media(color_scheme=scheme)
    login(page, "delete-owner")
    page.locator("#account-data summary").click()
    delete = page.locator("#account-delete")
    assert_readable(delete, delete)
    delete.hover()
    assert_readable(delete, delete)
    delete.click()
    dialog = page.locator("#delete-review")
    expect(dialog).to_be_visible()
    confirm = page.locator("#delete-confirm")
    assert_readable(confirm, confirm)
    confirm.hover()
    assert_readable(confirm, confirm)
    click(page, "delete-cancel")
    assert "DELETE" not in calls


def test_account_data_and_deletion(devices):
    page, second, login, click, calls, _ = devices
    preview_csv(page, "Item,Type,Qty\nTest blade 1,Blade,2")
    click(page, "apply-backup")
    guest = page.evaluate("JSON.stringify(localStorage)")
    login(page, "delete-owner")
    click(page, "compare-replace")
    click(page, "compare-save")
    expect(page.locator("#account-summary")).to_contain_text("2 copies")
    login(second, "delete-owner")
    page.locator("#account-data summary").click()
    with page.expect_download() as download:
        click(page, "account-data-export")
    data = json.loads(download.value.path().read_text())
    assert data["firebase_uid"] == "delete-owner"
    assert data["inventory"]["rows"][0]["quantity"] == 2
    assert len(data["session_expirations"]) == 2
    click(page, "account-delete")
    expect(page.locator("#delete-review")).to_be_visible()
    assert_no_overflow(page)
    click(page, "delete-cancel")
    assert "DELETE" not in calls
    click(page, "account-delete")
    click(page, "delete-confirm")
    expect(page.locator("#account-feedback")).to_contain_text("Account deleted")
    expect(page.locator("#account-name")).to_be_empty()
    assert calls.count("DELETE") == 1
    assert page.evaluate("JSON.stringify(localStorage)") == guest
    expect(page.get_by_label("Test blade 1 quantity")).to_have_value("2")
    click(second, "account-reload")
    expect(second.locator("#google-login")).to_be_visible()
    expect(second.locator("#account-rows")).to_be_empty()
    expect(second.get_by_label("Test blade 1 quantity")).to_have_value("0")
    page.reload()
    expect(page.locator("#google-login")).to_be_visible()
    expect(page.get_by_label("Test blade 1 quantity")).to_have_value("2")


@pytest.mark.parametrize("case", ["explicit-null", "omitted-id", "after-patch"])
def test_large_account_backup_round_trip(devices, case):
    page, _, login, click, _, _ = devices
    login(page, "large-backup")
    # Each initial PUT fits 4 MiB. Omitted IDs add 18 bytes per exported row.
    # The PATCH case starts one byte below 4 MiB and adds a matched blade.
    initial_bytes = page.evaluate(
        """async (testCase) => {
            const patched = testCase === "after-patch";
            const rows = Array.from({ length: patched ? 9999 : 10000 }, (_, i) => {
                const wide = testCase === "omitted-id" ? 64 : patched && i < 2350 ? 58 : 57;
                const name = "日".repeat(wide) + String(i).padStart(250 - wide, "a");
                const row = {kind: "blade", name, quantity: 1};
                if (testCase !== "omitted-id") row.part_id = null;
                return row;
            });
            await replaceAccountInventory(rows, 0);
            return new Blob([JSON.stringify({version: 0, rows})]).size;
        }""",
        case,
    )
    assert initial_bytes <= 4 * 1024**2
    if case == "after-patch":
        assert initial_bytes == 4 * 1024**2 - 1
        field = page.get_by_label("Test blade 1 quantity")
        field.fill("1")
        field.press("Tab")
    expect(page.locator("#account-summary")).to_contain_text("10000 copies")
    saved = page.evaluate("accountInventory")
    with page.expect_download() as download:
        click(page, "account-export")
    path = download.value.path()
    assert path.stat().st_size > 4 * 1024**2
    if case == "omitted-id":
        assert path.stat().st_size > 4 * 1024**2 + 32 * 1024
    page.locator("#account-file").set_input_files(path)
    unresolved = 9999 if case == "after-patch" else 10000
    expect(page.locator("#backup-summary")).to_contain_text(f"{unresolved} unresolved rows")
    click(page, "apply-backup")
    expect(page.locator("#account-sync-status")).to_have_text("Account inventory imported.")
    restored = page.evaluate("accountInventory")
    assert restored["version"] == saved["version"] + 1
    assert restored["rows"] == saved["rows"]


def test_account_backup_round_trip(devices):
    page, second, login, click, calls, _ = devices
    csv = "Item,Type,Qty\n" + "\n".join(
        f"Test {kind} {n},{kind},{qty}"
        for qty, (kind, n) in enumerate(
            ((kind, n) for kind in ("blade", "ratchet", "bit") for n in range(1, 4)), 1
        )
    )
    preview_csv(page, csv + "\nMissing,Bit,12")
    click(page, "apply-backup")
    guest = page.evaluate("JSON.stringify(localStorage)")
    login(page, "backup-owner")
    click(page, "compare-replace")
    click(page, "compare-save")
    expect(page.locator("#account-summary")).to_contain_text("57 copies")
    login(second, "backup-owner")

    def export(device):
        with device.expect_download() as download:
            click(device, "account-export")
        return json.loads(download.value.path().read_text())

    def review(device, backup):
        device.locator("#account-file").set_input_files(
            {
                "name": "account.json",
                "mimeType": "application/json",
                "buffer": json.dumps(backup).encode(),
            }
        )
        expect(device.get_by_role("dialog", name="Review account import")).to_be_visible()

    backup = export(page)
    assert len(backup["rows"]) == 10
    assert sorted(row["quantity"] for row in backup["rows"]) == [*range(1, 10), 12]
    assert all("part_id" not in row for row in backup["rows"])
    assert [row["name"] for row in backup["rows"] if row["unresolved"]] == ["Missing"]
    second.on("dialog", lambda dialog: dialog.accept())
    click(second, "clear-inventory")
    expect(second.locator("#account-summary")).to_contain_text("0 copies")
    assert export(page)["rows"] == []
    click(page, "account-reload")
    expect(page.locator("#account-summary")).to_contain_text("0 copies")
    calls.clear()
    review(page, backup)
    expect(page.locator("#matched-list li")).to_have_count(9)
    expect(page.locator("#backup-unresolved-list")).to_contain_text("Missing · bit × 12")
    assert_no_overflow(page)
    click(page, "cancel-backup")
    assert "PUT" not in calls
    assert export(page)["rows"] == []
    review(page, backup)
    field = second.get_by_label("Test blade 1 quantity")
    second.locator("#owned-only").uncheck()
    field.fill("99")
    field.press("Tab")
    expect(field).to_have_value("99")
    click(page, "apply-backup")
    expect(page.locator("#account-sync-status")).to_contain_text("Another device")
    assert [row["quantity"] for row in export(page)["rows"]] == [99]

    for _ in range(2):
        review(page, backup)
        click(page, "apply-backup")
        expect(page.locator("#account-sync-status")).to_have_text("Account inventory imported.")
        assert export(page) == backup
        page.reload()
        expect(page.locator("#account-summary")).to_contain_text("57 copies")
        for row in backup["rows"]:
            if not row["unresolved"]:
                expect(page.get_by_label(row["name"] + " quantity")).to_have_value(
                    str(row["quantity"])
                )
        assert export(page) == backup
    ambiguous = {
        **backup,
        "rows": [*backup["rows"], {"kind": "blade", "name": "First blade", "quantity": 7}],
    }
    review(page, ambiguous)
    expect(page.locator("#backup-unresolved-list li")).to_have_count(3)
    click(page, "apply-backup")
    expect(page.locator("#account-summary")).to_contain_text("3 unresolved")
    assert page.evaluate("JSON.stringify(localStorage)") == guest
    assert second.evaluate("localStorage.length") == 0
