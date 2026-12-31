"""Exercise the compiled hosted preview with synthetic data and same-origin assets."""

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import expect

from app.frontend import DIST
from app.hosted import create_hosted_app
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
            response = client.request(
                request.method,
                request.url,
                headers=request.all_headers(),
                content=request.post_data_buffer,
            )
            route.fulfill(
                status=response.status_code, headers=dict(response.headers), body=response.content
            )

        page.route(hosted_environment + "/**", serve)
        page.set_viewport_size({"width": 320, "height": 800})
        page.goto(hosted_environment + "/preview")
        yield client


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_preview_information(hosted_preview, page, scheme):
    page.get_by_role("combobox", name="Theme").select_option(scheme)
    page.get_by_role("link", name="Browse imported evidence").click()
    expect(page.get_by_role("heading", name="Blade Meta")).to_be_visible()
    for title in ("Privacy", "Support", "Sources"):
        page.get_by_role("link", name=title, exact=True).first.click()
        expect(page).to_have_title(f"{title} · BeyBuilder")
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(page.locator("html")).to_have_attribute("data-theme", scheme)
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
