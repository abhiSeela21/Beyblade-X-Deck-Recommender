"""Run the hosted UI in Chromium against the scratch app without external traffic."""

from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect

from app.hosted_traffic import LIMITS
from tests.browser.test_layout import assert_no_overflow

pytestmark = [pytest.mark.browser, pytest.mark.parametrize("factory", ["postgres"], indirect=True)]


@pytest.fixture
def guest_page(page, guest_app, hosted_environment):
    requests = []
    with TestClient(guest_app, base_url=hosted_environment) as client:

        def serve(route):
            request = route.request
            url = urlsplit(request.url)
            requests.append(url.path)
            if url.path.startswith(("/api/guest/", "/api/meta/")):
                assert "cookie" not in request.all_headers()
            response = client.request(
                request.method,
                request.url,
                content=request.post_data_buffer,
                headers=request.all_headers(),
            )
            route.fulfill(
                status=response.status_code, headers=dict(response.headers), body=response.content
            )

        # Chromium uses the configured HTTPS origin. The transport stays in process.
        page.route(f"{hosted_environment}/**", serve)
        page.context.add_cookies(
            [{"url": hosted_environment, "name": "fixture", "value": "synthetic"}]
        )
        page.goto(hosted_environment)
        expect(page.locator("#build-button")).to_be_enabled()
        yield page
    assert all(
        path in ("/", "/api/account/session")
        or path.startswith(("/static/", "/api/guest/", "/api/meta/"))
        for path in requests
    )


def preview_csv(page, csv):
    page.locator("#csv-file").set_input_files(
        {"name": "fixture.csv", "mimeType": "text/csv", "buffer": csv.encode()}
    )
    expect(page.get_by_role("dialog", name="Review CSV import")).to_be_visible()


@pytest.mark.parametrize("width", [375, 1440])
def test_guest_inventory_preview_reload_build_and_clear(guest_page, inventory_csv, width):
    page = guest_page
    page.set_viewport_size({"width": width, "height": 900})
    expect(page.locator("#guest-inventory-note")).to_contain_text("This device")
    expect(page.locator("#account-login, #load-sample")).to_have_count(0)
    expect(page.locator("#eligible-count")).to_have_text("1")
    assert_no_overflow(page)
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    csv = inventory_csv.replace("Test blade 1", "First blade") + "\nUnmatched,Bit,2"
    preview_csv(page, csv)
    expect(page.locator("#backup-summary")).to_contain_text("9 matched owned parts")
    expect(page.locator("#backup-summary")).to_contain_text("1 unresolved")
    page.locator("#matched-inventory summary").click()
    expect(page.locator("#matched-list")).to_contain_text("Test blade 1 · blade × 1")
    page.locator("#cancel-backup").click()
    expect(page.locator("#inventory-count")).to_have_text("1 part")
    preview_csv(page, csv)
    page.locator("#apply-backup").click()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    expect(page.locator("#unresolved-count")).to_have_text("Unresolved rows (1)")
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity")).to_have_value("1")
    page.locator("#build-button").click()
    cards = page.locator(".result-card")
    expect(cards).to_have_count(3)
    expect(cards.first).to_contain_text("3/3 REPORTED")
    expect(page.locator(".explanation")).to_contain_text("3 total combo-event supports")
    for card in cards.all():
        expect(card.locator(".bey-comp-chip")).to_have_count(9)
        expect(card).not_to_contain_text("Unmatched")
        card.get_by_role("button", name="Check lineup").click()
        expect(card).to_contain_text("Passed base deck checks.")
    evidence = cards.first.locator(".report-evidence").first
    evidence.locator("summary").click()
    expect(evidence.locator(".source-link")).to_have_attribute(
        "href", "https://worldbeyblade.org/Thread-synthetic-fixture"
    )
    expect(evidence.locator(".report-stage-link")).to_have_attribute(
        "href", "https://worldbeyblade.org/Thread-synthetic-stage"
    )
    assert_no_overflow(page)
    page.locator("#clear-inventory").click()
    expect(cards).to_have_count(0)
    expect(page.locator("#unresolved-inventory")).to_be_hidden()
    assert page.evaluate("localStorage.getItem('deck-scout-guest-inventory-v1')") is None
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("0 parts")
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity")).to_have_value("0")


def test_guest_retry_keeps_inventory_and_explorer(guest_page, monkeypatch):
    page = guest_page
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1205)
    monkeypatch.setitem(LIMITS, "recommendations", (1, 2))
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    page.locator("#build-button").click()
    expect(page.locator("#build-button")).to_be_enabled()
    page.locator("#build-button").click()
    expect(page.locator("#result-message")).to_contain_text("Try again in 55 seconds")
    page.locator("#nav-meta").click()
    expect(page.locator(".meta-card").first).to_be_visible()
    page.locator("#nav-builder").click()
    expect(page.locator("#inventory-count")).to_have_text("1 part")
    monkeypatch.setattr("app.hosted_traffic.database_seconds", lambda session: 1260)
    page.locator("#build-button").click()
    expect(page.locator("#build-button")).to_be_enabled()
    expect(page.locator("#result-message")).not_to_contain_text("Try again in 55 seconds")


def test_guest_explorer_citations_and_inventory(guest_page):
    page = guest_page
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    page.get_by_role("link", name="Browse imported evidence").click()
    blade = page.locator(".meta-card").filter(has_text="Test blade 1")
    blade.locator(".meta-row-btn").click()
    blade.locator(".meta-details-link").click()
    expect(page.locator("#blade-details-title")).to_have_text("Test blade 1")
    expect(page.locator("#blade-details-body .combo-result-card")).to_have_count(1)
    page.go_back()
    blade.locator(".meta-combo-link").click()
    evidence = page.locator("#combo-list .report-evidence")
    evidence.locator("summary").click()
    expect(evidence).to_contain_text("Place 1")
    expect(evidence).to_contain_text("First stage (3on3)")
    expect(evidence.locator(".report-stage-link")).to_have_attribute(
        "href", "https://worldbeyblade.org/Thread-synthetic-stage"
    )
    page.get_by_role("link", name="Inventory & Deck Builder").click()
    expect(page.locator("#inventory-count")).to_have_text("1 part")
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity")).to_have_value("1")


@pytest.mark.parametrize("guest_app", ["capacity"], indirect=True)
def test_guest_capacity_error_preserves_inventory(guest_page):
    page = guest_page
    csv = "Item,Type,Qty\n" + "\n".join(
        f"Test {kind} {n},{kind},1" for kind in ("blade", "ratchet", "bit") for n in range(1, 65)
    )
    preview_csv(page, csv)
    page.locator("#apply-backup").click()
    expect(page.locator("#inventory-count")).to_have_text("192 parts")
    page.locator("#build-button").click()
    expect(page.locator("#result-message")).to_contain_text("250,000 candidate combos")
    expect(page.locator(".result-card")).to_have_count(0)
    expect(page.locator("#inventory-count")).to_have_text("192 parts")
    expect(page.locator("#build-button")).to_be_enabled()
