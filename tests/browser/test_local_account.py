import pytest
from playwright.sync_api import expect

from tests.browser.test_layout import assert_no_overflow


@pytest.mark.browser
@pytest.mark.parametrize("browser_app", ["accounts"], indirect=True)
def test_copy_guest_inventory_into_private_account(page, browser_app):
    page.set_viewport_size({"width": 320, "height": 900})
    page.goto(browser_app)
    rows = [
        {"kind": "blade", "name": "Test blade 1", "quantity": 3},
        {"kind": "bit", "name": "Unlisted fixture", "quantity": 4},
    ]
    page.evaluate(
        "(rows) => localStorage.setItem('deck-scout-inventory-v1', JSON.stringify(rows))", rows
    )
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    page.get_by_text("Local account inventory", exact=True).click()
    assert_no_overflow(page)
    page.get_by_label("Username", exact=True).fill("browser-owner")
    page.get_by_label("Password", exact=True).fill("fixture password")
    page.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.locator("#account-summary")).to_have_text(
        "Saved account inventory · 0 copies · 0 unresolved rows"
    )
    page.get_by_role("button", name="Review guest copy").click()
    expect(page.locator("#account-summary")).to_have_text(
        "Guest copy preview · 7 copies · 1 unresolved rows"
    )
    page.get_by_role("button", name="Save inventory to account").click()
    expect(page.locator("#account-feedback")).to_have_text("Inventory saved to your account.")
    assert_no_overflow(page)
    page.reload()
    page.get_by_text("Local account inventory", exact=True).click()
    expect(page.locator("#account-summary")).to_have_text(
        "Saved account inventory · 7 copies · 1 unresolved rows"
    )
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("button", name="Sign in", exact=True)).to_be_visible()
    expect(page.locator("#account-rows")).to_be_empty()
    assert page.evaluate("JSON.parse(localStorage.getItem('deck-scout-inventory-v1'))") == rows
