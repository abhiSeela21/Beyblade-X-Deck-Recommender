import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.browser


def import_csv(page, csv_text):
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Import CSV").click()
    chooser.value.set_files(
        {"name": "synthetic-inventory.csv", "mimeType": "text/csv", "buffer": csv_text.encode()}
    )
    expect(page.locator("#inventory-feedback")).to_contain_text("Inventory imported")


def test_import_rank_sources_and_persistence(page, browser_app, inventory_csv):
    page.goto(browser_app)
    expect(page.locator("#eligible-count")).to_have_text("1")
    import_csv(page, inventory_csv)
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    page.reload()
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity", exact=True)).to_have_value(
        "1"
    )
    page.get_by_role("button", name="Rank my lineups").click()
    cards = page.locator(".result-card")
    expect(cards).to_have_count(3)
    top = cards.first
    expect(top).to_contain_text("3/3 REPORTED")
    expect(top).to_contain_text("Deck composition passed WBO base 3on3 checks")
    expect(top).to_contain_text("3 total combo-event supports")
    top.get_by_text("Eligible event evidence (1)", exact=True).first.click()
    source = top.get_by_role("link", name=re.compile("Synthetic event")).first
    expect(source).to_be_visible()
    expect(source).to_have_attribute("href", "https://worldbeyblade.org/Thread-synthetic-fixture")
    page.get_by_role("link", name="Browse imported evidence").click()
    expect(page.get_by_role("heading", name="Synthetic event — not real evidence")).to_be_visible()
    expect(page.get_by_text("ELIGIBLE 3ON3 STAGE", exact=True)).to_have_count(3)


def test_sample_preview_and_changed_inventory(page, browser_app):
    page.goto(browser_app)
    page.get_by_role("button", name="Load sample", exact=True).click()
    expect(page.locator("#preview-consent")).to_be_checked()
    page.get_by_role("button", name="Generate preview").click()
    expect(page.locator(".result-card").first).to_contain_text("LEGALITY NOT CERTIFIED")
    page.get_by_role("button", name="Add one Dran Sword", exact=True).click()
    expect(page.locator("#result-message")).to_contain_text("Inventory changed")
    page.get_by_role("button", name="Clear", exact=True).click()
    expect(page.locator("#inventory-count")).to_have_text("0 parts")
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("0 parts")


def test_invalid_csv_preserves_inventory_and_allows_retry(page, browser_app, inventory_csv):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    page.locator("#csv-file").set_input_files(
        {"name": "invalid.csv", "mimeType": "text/csv", "buffer": b"Item,Type,Qty\nBad,Blade,no"}
    )
    expect(page.locator("#inventory-feedback")).to_have_class("notice error")
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    import_csv(page, inventory_csv)
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card").first).to_contain_text("3/3 REPORTED")


@pytest.mark.parametrize("browser_app", ["broad", "broad_sparse"], indirect=True)
def test_broad_inventory_to_results_with_sparse_evidence(page, browser_app, request):
    page.goto(browser_app)
    csv_text = "Item,Type,Qty\n" + "\n".join(
        f"Test {kind} {number},{kind.title()},1"
        for kind in ("blade", "ratchet", "bit")
        for number in range(1, 19)
    )
    import_csv(page, csv_text)
    expect(page.locator("#inventory-count")).to_have_text("54 parts")
    page.reload()
    expect(page.get_by_role("spinbutton", name="Test blade 18 quantity", exact=True)).to_have_value(
        "1"
    )
    with page.expect_response(
        lambda response: (
            response.url.endswith("/recommendations") and response.request.method == "POST"
        )
    ) as response:
        page.get_by_role("button", name="Rank my lineups").click()
    result = response.value.json()
    assert result["status"] == "ok"
    assert result["candidate_count"] == 5832
    complete = request.node.callspec.params["browser_app"] == "broad"
    assert result["search_space"]["searched_candidates"] == (4 if complete else 5832)
    expect(page.locator(".result-card")).to_have_count(3)
    for i, card in enumerate(page.locator(".result-card").all()):
        expect(card).to_contain_text("3/3 REPORTED" if complete or i == 0 else "2/3 REPORTED")
        expect(card).to_contain_text("Deck composition passed WBO base 3on3 checks")
    top = page.locator(".result-card").first
    top.get_by_text("Eligible event evidence (1)", exact=True).first.click()
    expect(top.get_by_role("link", name=re.compile("Synthetic event")).first).to_be_visible()


@pytest.mark.parametrize("browser_app", ["simple"], indirect=True)
def test_simple_ratchet_inventory_to_results(page, browser_app, simple_snapshot):
    page.goto(browser_app)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},1" for p in simple_snapshot["parts"]
    )
    import_csv(page, csv)
    expect(page.locator("#inventory-warning")).to_be_hidden()
    expect(page.get_by_text("Requires Simple ratchet", exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role("spinbutton", name="9-65 quantity", exact=True)).to_have_value("1")
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)
    top = page.locator(".result-card").first
    expect(top).to_contain_text("3/3 REPORTED")
    expect(top).to_contain_text("Blade: ClockMirage")
    expect(top).to_contain_text("Ratchet: 9-65")
    expect(top).to_contain_text("Deck composition passed WBO base 3on3 checks")


@pytest.mark.parametrize("browser_app", ["assemblies"], indirect=True)
def test_mixed_assemblies_import_rank_components_and_persistence(
    page, browser_app, assembly_snapshot
):
    page.goto(browser_app)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},{2 if p['kind'] == 'lockChip' else 1}"
        for p in assembly_snapshot["parts"]
    )
    import_csv(page, csv)
    expect(page.get_by_role("heading", name="Lock chips", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Over blades", exact=True)).to_be_visible()
    expect(page.locator("#inventory-warning")).to_be_hidden()
    page.reload()
    expect(page.get_by_role("spinbutton", name="Dran quantity", exact=True)).to_have_value("2")
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)
    top = page.locator(".result-card").first
    expect(top).to_contain_text("3/3 REPORTED")
    expect(top).to_contain_text("4 total combo-event supports")
    expect(top).to_contain_text("BulletGriffon")
    expect(top).to_contain_text("Lock chip: Dran")
    expect(top).to_contain_text("Over blade: Break")
    expect(top).to_contain_text("Assist blade: Wheel")
    expect(top).to_contain_text("Deck composition passed WBO base 3on3 checks")
    top.get_by_text("Eligible event evidence (2)", exact=True).click()
    expect(top.get_by_role("link", name=re.compile("Synthetic event")).first).to_be_visible()
