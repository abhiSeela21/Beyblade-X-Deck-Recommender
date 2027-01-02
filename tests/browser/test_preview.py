"""Exercise the compiled hosted preview with synthetic data and same-origin assets."""

import json

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect

from app.frontend import DIST
from app.hosted import create_hosted_app
from scripts.hosted_session_admin import open_registration
from tests.browser.test_hosted_sync import APP, AUTH, claims
from tests.browser.test_layout import assert_no_overflow, assert_readable

pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first"),
]


@pytest.fixture
def hosted_preview(page, guest_app, hosted_environment, monkeypatch):
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "fixture-key")
    monkeypatch.setenv("FIREBASE_WEB_APP_ID", "fixture-app")
    with TestClient(create_hosted_app(preview=True), base_url=hosted_environment) as client:

        def serve(route):
            request = route.request
            client.cookies.clear()
            response = client.request(
                request.method,
                request.url,
                headers=request.all_headers(),
                content=request.post_data_buffer,
            )
            headers = dict(response.headers)
            if "set-cookie" in headers:
                headers["set-cookie"] = "\n".join(response.headers.get_list("set-cookie"))
            route.fulfill(status=response.status_code, headers=headers, body=response.content)

        page.route(hosted_environment + "/**", serve)
        page.set_viewport_size({"width": 320, "height": 800})
        page.goto(hosted_environment + "/preview")
        yield client


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_preview_information(hosted_preview, page, scheme):
    page.get_by_role("combobox", name="Theme").select_option(scheme)
    expect(page.locator("html")).to_have_attribute("data-theme", scheme)
    canvas = "rgb(12, 14, 19)" if scheme == "dark" else "rgb(247, 248, 251)"
    page.get_by_role("link", name="Browse imported evidence").click()
    expect(page.get_by_role("heading", name="Blade Meta")).to_be_visible()
    for title in ("Privacy", "Support", "Sources"):
        page.get_by_role("link", name=title, exact=True).first.click()
        expect(page).to_have_title(f"{title} · BeyBuilder")
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(page.locator("html")).to_have_attribute("data-theme", scheme)
        expect(page.locator("body")).to_have_css("background-color", canvas)
        assert_readable(page.locator("main p").first, page.locator("body"))
        assert_no_overflow(page)
        if title == "Support":
            expect(page.locator("a[href^='mailto:']")).to_have_attribute(
                "href", "mailto:support@example.test"
            )
    expect(page.locator("main")).to_contain_text("Takara Tomy and Hasbro")
    expect(page.locator("main")).to_contain_text("no affiliation")
    page.get_by_role("link", name="Return to BeyBuilder").click()
    expect(page.get_by_role("heading", name="Inventory")).to_be_visible()


@pytest.mark.parametrize("browser_app", ["preview_accounts"], indirect=True)
def test_preview_local_login(browser_app, page):
    page.set_viewport_size({"width": 320, "height": 800})
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    page.goto(browser_app + "/preview")
    page.get_by_role("button", name="Account", exact=True).click()
    observer = page.context.new_page()
    observer.goto(browser_app + "/preview")
    observer.get_by_role("button", name="Account", exact=True).click()
    assert_no_overflow(page)
    page.get_by_label("Username").fill("browser-owner")
    page.get_by_label("Password").fill("wrong")
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Invalid username or password")
    expect(page.get_by_label("Password")).to_have_value("")
    expect(page.get_by_label("Username")).to_have_value("browser-owner")
    page.get_by_label("Password").fill("fixture password")
    page.get_by_role("button", name="Sign in", exact=True).click()
    profile = page.get_by_role("button", name="Profile")
    expect(profile).to_be_visible()
    expect(profile).to_be_focused()
    expect(observer.get_by_role("button", name="Profile")).to_be_visible()
    page.reload()
    expect(profile).to_be_visible()
    assert not any("firebase" in url for url in requests)
    page.evaluate("""localStorage.setItem('deck-scout-inventory-v1', JSON.stringify([
        {kind: 'blade', name: 'Test blade 1', quantity: 3},
        {kind: 'bit', name: 'Unknown', quantity: 2}
    ]))""")
    profile.click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("0 copies")
    page.get_by_role("button", name="Review guest copy").click()
    expect(dialog).to_contain_text("Unknown · bit × 2 (unresolved)")
    expect(page.get_by_role("button", name="Save inventory to account")).to_be_focused()
    assert_no_overflow(page)
    page.get_by_role("button", name="Save inventory to account").click()
    expect(dialog).to_contain_text("5 copies")
    expect(page.get_by_role("button", name="Review guest copy")).to_be_focused()
    with page.expect_response("**/api/account/inventory"):
        page.get_by_role("button", name="Reload saved inventory").click()
    expect(dialog).to_contain_text("5 copies")
    second = page.context.new_page()
    second.goto(browser_app + "/preview")
    second.get_by_role("button", name="Profile").click()
    expect(second.get_by_role("dialog")).to_contain_text("5 copies")
    page.get_by_role("button", name="Sign out").click()
    expect(second.get_by_role("dialog")).to_have_count(0)
    expect(second.get_by_role("button", name="Account", exact=True)).to_be_enabled()
    expect(second.get_by_role("button", name="Account", exact=True)).to_be_focused()
    expect(observer.get_by_role("button", name="Account", exact=True)).to_be_enabled()
    expect(observer.get_by_role("dialog")).to_have_count(0)
    observer.close()
    second.close()
    expect(page.get_by_role("button", name="Account", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Account", exact=True)).to_be_focused()
    expect(dialog).to_have_count(0)
    page.reload()
    expect(page.get_by_role("button", name="Account", exact=True)).to_be_enabled()


@pytest.mark.parametrize("browser_app", ["preview_accounts"], indirect=True)
def test_preview_session_expiry(browser_app, page):
    page.goto(browser_app + "/preview")
    page.get_by_role("button", name="Account", exact=True).click()
    page.get_by_label("Username").fill("browser-owner")
    page.get_by_label("Password").fill("fixture password")
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_role("button", name="Profile").click()
    expect(page.get_by_role("dialog")).to_contain_text("0 copies")
    page.context.clear_cookies()
    page.get_by_role("button", name="Reload saved inventory").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.get_by_text("Session ended. Sign in again.")).to_be_visible()
    expect(page.get_by_role("button", name="Account", exact=True)).to_be_enabled()


@pytest.mark.parametrize("factory", ["postgres"], indirect=True)
def test_preview_google_login(hosted_preview, page, factory):
    with factory.begin() as session:
        open_registration(session, project_id="deck-scout-fixture")
    hosted_preview.app.state.verify_id_token = claims
    auth = AUTH.replace(
        "window.active = true;",
        """
        if (!window.syntheticUid) {
          throw Object.assign(new Error("closed"), {code: "auth/popup-closed-by-user"});
        }
        window.active = true;
        """,
    )

    def sdk(route):
        route.fulfill(
            content_type="text/javascript",
            headers={"Access-Control-Allow-Origin": "*"},
            body=APP if route.request.url.endswith("firebase-app.js") else auth,
        )

    page.route("https://www.gstatic.com/firebasejs/**", sdk)
    posts = []
    page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
    login = page.get_by_role("button", name="Sign in with Google")
    login.click()
    expect(page.get_by_role("alert")).to_contain_text("Sign-in canceled")
    expect(login).to_be_enabled()
    assert page.evaluate("window.deleted")
    assert posts == []
    assert_no_overflow(page)

    page.set_viewport_size({"width": 1440, "height": 900})
    page.evaluate("window.syntheticUid = 'preview-owner'")
    login.click()
    profile = page.get_by_role("button", name="Profile")
    expect(profile).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)
    assert page.evaluate("window.active === false && window.deleted")
    assert [url.rsplit("/", 1)[1] for url in posts] == ["csrf", "session"]
    assert page.evaluate("localStorage.length") == 0
    page.reload()
    expect(profile).to_be_visible()
    profile.click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("Google account")
    expect(dialog).to_contain_text("0 copies")
    page.evaluate("""localStorage.setItem('deck-scout-guest-inventory-v1', JSON.stringify([
        {kind: 'blade', name: 'Test blade 1', quantity: 3}
    ]))""")
    page.get_by_role("button", name="Review guest copy").click()
    choice = dialog.get_by_role("combobox")
    expect(choice).to_have_value("account")
    choice.select_option("guest")
    page.route(
        "**/api/account/inventory",
        lambda route: route.fulfill(
            status=429, headers={"Retry-After": "5"}, json={"detail": "Retry later"}
        ),
        times=1,
    )
    page.get_by_role("button", name="Save choices").click()
    expect(dialog.get_by_role("alert")).to_contain_text("5 seconds")
    expect(choice).to_have_value("guest")
    page.get_by_role("button", name="Save choices").click()
    expect(dialog).to_contain_text("3 copies")
    with page.expect_download() as backup:
        page.get_by_role("button", name="Export inventory").click()
    assert backup.value.suggested_filename == "deck-scout-account-inventory.json"
    page.locator("input[type=file]").set_input_files(backup.value.path())
    expect(dialog).to_contain_text("Review account import")
    expect(page.get_by_role("button", name="Confirm account import")).to_be_focused()
    page.get_by_role("button", name="Cancel", exact=True).click()
    expect(page.get_by_role("button", name="Import to account")).to_be_focused()
    alias_backup = {
        "format": "deck-scout-account-inventory",
        "version": 1,
        "rows": [
            {"kind": "blade", "name": "First blade", "quantity": 2},
            {"kind": "bit", "name": "Unknown", "quantity": 1, "unresolved": True},
        ],
    }
    page.locator("input[type=file]").set_input_files(
        {
            "name": "alias.json",
            "mimeType": "application/json",
            "buffer": json.dumps(alias_backup).encode(),
        }
    )
    expect(dialog).to_contain_text("Test blade 1 · blade × 2")
    expect(dialog).to_contain_text("Unknown · bit × 1 (unresolved)")
    page.get_by_role("button", name="Cancel", exact=True).click()
    page.get_by_role("button", name="Review guest copy").click()
    expect(dialog).to_contain_text("Both copies match")
    page.get_by_role("button", name="Cancel", exact=True).click()
    page.get_by_text("Account data and deletion", exact=True).click()
    with page.expect_download() as download:
        page.get_by_role("button", name="Download account data").click()
    assert download.value.suggested_filename == "deck-scout-account-data.json"
    data = json.loads(download.value.path().read_text())
    assert data["format"] == "deck-scout-account-data"
    assert data["version"] == 1
    assert data["firebase_uid"] == "preview-owner"
    assert data["inventory"]["rows"][0]["quantity"] == 3
    assert data["session_expirations"]
    assert "csrf_token" not in data
    page.get_by_role("button", name="Sign out").click()
    expect(login).to_be_enabled()
    page.evaluate("window.syntheticUid = 'preview-owner'")
    login.click()
    expect(dialog).to_contain_text("Both copies match")
    dialog.get_by_role("button", name="Cancel", exact=True).click()
    expect(dialog).to_contain_text("3 copies")
    page.get_by_text("Account data and deletion", exact=True).click()
    deleted = []
    hosted_preview.app.state.capture_deletion = lambda owner, timestamp: deleted.append(str(owner))
    guest = page.evaluate("JSON.stringify(localStorage)")
    delete = page.get_by_role("button", name="Delete account", exact=True)
    delete.click()
    confirmation = page.get_by_role("alertdialog")
    expect(confirmation).to_contain_text("permanently deletes")
    expect(confirmation.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Escape")
    expect(dialog).to_contain_text("3 copies")
    expect(delete).to_be_focused()
    assert deleted == []
    delete.click()
    confirmation.get_by_role("button", name="Permanently delete account").click()
    expect(login).to_be_visible()
    expect(page.get_by_text("Account deleted. All devices signed out.")).to_be_visible()
    assert deleted == [data["account_id"]]
    assert page.evaluate("JSON.stringify(localStorage)") == guest
    page.reload()
    expect(login).to_be_enabled()
