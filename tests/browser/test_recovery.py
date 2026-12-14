import pytest
from playwright.sync_api import expect

from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


@pytest.mark.parametrize("endpoint", ["/parts", "/evidence"])
def test_startup_connection_failure_and_retry(page, browser_app, endpoint):
    pattern = "**" + endpoint
    page.route(pattern, lambda route: route.abort())
    page.goto(browser_app)
    expect(page.locator("#connection-status")).to_contain_text("Could not reach Deck Scout")
    expect(page.locator("#build-button")).to_be_disabled()
    page.unroute(pattern)
    page.get_by_role("button", name="Retry connection").click()
    expect(page.locator("#connection-status")).to_be_hidden()
    expect(page.get_by_role("button", name="Rank my lineups")).to_be_enabled()
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity", exact=True)).to_be_visible()


@pytest.mark.parametrize("failure", ["network", "html"])
def test_build_failure_is_visible_and_retry_succeeds(page, browser_app, inventory_csv, failure):
    page.goto(browser_app)
    import_csv(page, inventory_csv)

    def fail(route):
        if failure == "network":
            route.abort()
        else:
            route.fulfill(status=503, content_type="text/html", body="<h1>Unavailable</h1>")

    page.route("**/recommendations", fail)
    page.get_by_role("button", name="Rank my lineups").click()
    error = "Could not reach Deck Scout" if failure == "network" else "unreadable response"
    expect(page.locator("#result-message")).to_contain_text(error)
    expect(page.get_by_role("button", name="Rank my lineups")).to_be_enabled()
    expect(page.locator("#results")).to_have_attribute("aria-busy", "false")
    page.unroute("**/recommendations")
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card").first).to_contain_text("3/3 REPORTED")
    expect(page.get_by_role("heading", name="Lineup 01", exact=True)).to_be_focused()


@pytest.mark.parametrize("change", ["inventory", "profile"])
def test_changes_during_build_do_not_present_stale_results(
    page, browser_app, inventory_csv, change
):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    pending = []
    page.route("**/recommendations", lambda route: pending.append(route))
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator("#build-button")).to_be_disabled()
    expect(page.locator("#results")).to_have_attribute("aria-busy", "true")
    if change == "inventory":
        page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    else:
        page.get_by_role("checkbox", name="Use draft preview", exact=False).check()
    assert len(pending) == 1
    pending.pop().continue_()
    expect(page.locator("#result-message")).to_contain_text("changed while building")
    expect(page.locator(".result-card")).to_have_count(0)
    expect(page.locator("#build-button")).to_be_enabled()
    page.unroute("**/recommendations")
    page.locator("#build-button").click()
    expect(page.locator(".result-card")).to_have_count(3)


def test_empty_inventory_and_unsupported_parts(page, browser_app, inventory_csv):
    page.goto(browser_app)
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(0)
    expect(page.locator("#result-message")).not_to_be_empty()
    import_csv(page, inventory_csv + "\nIntegrated fixture,Blade (built-in ratchet),1")
    expect(page.locator("#inventory-warning")).to_contain_text("Integrated fixture")
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)
    expect(page.locator("#results")).not_to_contain_text("Integrated fixture")
    expect(page.locator(".result-card").first).to_contain_text("3/3 REPORTED")


def test_quantity_limits_search_and_empty_owned_filter(page, browser_app):
    page.goto(browser_app)
    search = page.get_by_role("searchbox", name="Search parts")
    search.fill("Test blade 1")
    quantity = page.get_by_role("spinbutton", name="Test blade 1 quantity", exact=True)
    quantity.fill("120")
    quantity.press("Tab")
    expect(quantity).to_have_value("99")
    expect(page.get_by_role("button", name="Add one Test blade 1", exact=True)).to_be_disabled()
    quantity.fill("-4")
    quantity.press("Tab")
    expect(quantity).to_have_value("0")
    expect(page.get_by_role("button", name="Remove one Test blade 1", exact=True)).to_be_disabled()
    page.get_by_role("checkbox", name="Owned only", exact=True).check()
    expect(page.get_by_text("No matching parts.", exact=False)).to_be_visible()
