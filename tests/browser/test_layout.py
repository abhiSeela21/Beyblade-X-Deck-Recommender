import pytest
from playwright.sync_api import expect

from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


def assert_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def luminance(rgb):
    channels = [int(value) / 255 for value in rgb[4:-1].split(",")]
    red, green, blue = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    ]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def assert_readable(control, background):
    foreground = luminance(control.evaluate("el => getComputedStyle(el).color"))
    surface = luminance(background.evaluate("el => getComputedStyle(el).backgroundColor"))
    contrast = (max(foreground, surface) + 0.05) / (min(foreground, surface) + 0.05)
    assert contrast >= 4.5


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_inventory_count_contrast(page, browser_app, inventory_csv, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    badge = page.locator("#inventory-count")
    expect(badge).to_have_text("9 parts")
    assert_readable(badge, badge)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_owned_quantity_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    quantity = page.locator(".part-row.owned .quantity")
    expect(quantity.locator("input")).to_have_value("1")
    assert_readable(quantity.locator("input"), quantity)
    for button in quantity.locator("button").all():
        assert_readable(button, quantity)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_build_button_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme, reduced_motion="reduce")
    page.goto(browser_app)
    button = page.locator("#build-button")
    expect(button).to_be_enabled()
    assert_readable(button, button)
    button.hover()
    assert_readable(button, button)


@pytest.mark.parametrize("width", [320, 375, 640, 768, 1440])
def test_collection_results_and_evidence_fit_viewport(page, browser_app, inventory_csv, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(browser_app)
    expect(page.locator("#eligible-count")).to_have_text("1")
    assert_no_overflow(page)
    import_csv(page, inventory_csv)
    controls = page.locator(".quantity button, .quantity input, .inventory-actions button").filter(
        visible=True
    )
    assert controls.evaluate_all(
        "nodes => nodes.every(n => {const r = n.getBoundingClientRect();"
        " return r.width >= 36 && r.height >= 44;})"
    )
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)
    assert_no_overflow(page)
    page.goto(browser_app + "/events")
    expect(page.get_by_role("heading", name="Synthetic event — not real evidence")).to_be_visible()
    assert_no_overflow(page)


def test_keyboard_skip_search_and_quantity_controls(page, browser_app):
    page.goto(browser_app)
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to collection")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#workspace")).to_be_focused()
    search = page.get_by_role("searchbox", name="Search parts")
    search.fill("Test blade 1")
    expect(page.locator(".part-row")).to_have_count(1)
    page.get_by_role("button", name="Add one Test blade 1", exact=True).focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity", exact=True)).to_have_value(
        "1"
    )
    search.fill("No such part")
    expect(page.get_by_text("No matching parts.", exact=False)).to_be_visible()
    search.fill("")
    page.get_by_role("checkbox", name="Owned only", exact=True).check()
    expect(page.locator(".part-row")).to_have_count(1)
