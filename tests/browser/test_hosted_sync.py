"""Two independent Chromium devices, synthetic Firebase and real hosted HTTP handlers."""

import time
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect

from app.db import HostedProject
from tests.browser.test_hosted_guest import preview_csv
from tests.browser.test_layout import assert_no_overflow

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


def test_sync(page, browser, guest_app, factory, hosted_environment, monkeypatch):
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "fixture-key")
    monkeypatch.setenv("FIREBASE_WEB_APP_ID", "fixture-app")
    with factory.begin() as session:
        session.add(HostedProject(project_id="deck-scout-fixture", registration_open=True))
    page.set_viewport_size({"width": 375, "height": 900})
    other = browser.new_context(viewport={"width": 1440, "height": 900})
    second = other.new_page()
    errors = []
    second.on("pageerror", lambda error: errors.append(str(error)))
    calls = []
    drop = []
    with TestClient(guest_app, base_url=hosted_environment) as client:
        client.app.state.verify_id_token = claims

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
            if path.startswith("/api/account/inventory"):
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
            device.wait_for_function("!document.querySelector('#account-controls').disabled")
            assert device.locator("#account-name").is_visible(), device.locator(
                "#account-feedback"
            ).inner_text()
            assert device.evaluate("window.active === false && window.deleted")

        def quantity(device, number):
            return device.get_by_label(f"Test blade {number} quantity")

        def edit(device, number, value):
            field = quantity(device, number)
            field.fill(str(value))
            field.press("Tab")

        def check(device, number, value):
            expect(quantity(device, number)).to_have_value(str(value))

        for device in (page, second):
            device.route("**/*", serve)
            device.goto(hosted_environment)
            expect(device.locator("#google-login")).to_be_enabled()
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
        assert not errors
    other.close()
