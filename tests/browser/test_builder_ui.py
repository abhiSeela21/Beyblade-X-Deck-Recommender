import pytest
from playwright.sync_api import expect

from tests.browser.test_layout import assert_no_overflow
from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


def test_catalog_category_pills_live_counts_and_sprites(page, browser_app, inventory_csv):
    page.goto(browser_app)
    expect(page.get_by_role("button", name="All (0)", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    import_csv(page, inventory_csv)
    expect(page.get_by_role("button", name="All (9)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Blades (3)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Ratchets (3)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Bits (3)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="CX parts (0)", exact=True)).to_be_visible()

    # Catalog rows render inline 40x40 SVG sprites
    expect(page.locator("#catalog .part-row")).to_have_count(9)
    expect(page.locator("#catalog .part-row .part-sprite svg")).to_have_count(9)

    # Filter to Blades
    page.get_by_role("button", name="Blades (3)", exact=True).click()
    expect(page.get_by_role("button", name="Blades (3)", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator("#catalog .part-row")).to_have_count(3)

    # Increment quantity updates live category and All counts
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    expect(page.get_by_role("button", name="Blades (4)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="All (10)", exact=True)).to_be_visible()

    # Filter to CX parts with Owned only active -> empty state note
    page.get_by_role("button", name="CX parts (0)", exact=True).click()
    expect(page.get_by_text("No matching parts.", exact=False)).to_be_visible()

    # Clear resets all counts to 0
    page.get_by_role("button", name="Clear", exact=True).click()
    expect(page.get_by_role("button", name="All (0)", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Blades (0)", exact=True)).to_be_visible()


@pytest.mark.parametrize("browser_app", ["assemblies"], indirect=True)
def test_upgraded_lineup_cards_roman_slots_and_sprites(page, browser_app, assembly_snapshot):
    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(browser_app)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},1" for p in assembly_snapshot["parts"]
    )
    import_csv(page, csv)
    page.get_by_role("button", name="Rank my lineups").click()
    top = page.locator(".result-card").first
    expect(top).to_be_visible()
    assert_no_overflow(page)

    bey_cards = top.locator(".bey-card")
    expect(bey_cards).to_have_count(3)
    expect(bey_cards.nth(0).locator(".bey-slot-badge")).to_have_text("I")
    expect(bey_cards.nth(1).locator(".bey-slot-badge")).to_have_text("II")
    expect(bey_cards.nth(2).locator(".bey-slot-badge")).to_have_text("III")
    for card in bey_cards.all():
        expect(card.locator(".bey-hero .part-sprite svg")).to_have_count(1)
        expect(card.locator(".bey-comp-chip .part-sprite svg").first).to_be_visible()
    expect(top).to_contain_text("3/3 REPORTED")
    expect(top).to_contain_text("Blade:")
    expect(top).to_contain_text("Bit:")
    top.get_by_text("Eligible event evidence (1)", exact=True).first.click()
    expect(top.locator("details[open]").first).to_be_visible()
