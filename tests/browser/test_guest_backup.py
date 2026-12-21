import json

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.browser

KEY = "deck-scout-inventory-v1"


def export_backup(page, path):
    with page.expect_download() as download:
        page.get_by_role("button", name="Export backup").click()
    download.value.save_as(path)
    return json.loads(path.read_text())


def test_guest_backup_round_trip(page, browser_app, tmp_path):
    page.goto(browser_app)
    saved = [
        {"kind": "blade", "name": "Test blade 1", "quantity": 3},
        {"kind": "bit", "name": "Unlisted test bit", "quantity": 4},
    ]
    page.evaluate("([k,v]) => localStorage.setItem(k, JSON.stringify(v))", [KEY, saved])
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    backup = tmp_path / "inventory.json"
    assert export_backup(page, backup)["rows"] == saved
    page.get_by_role("button", name="Clear", exact=True).click()
    page.locator("#backup-file").set_input_files(backup)
    expect(page.locator("#backup-summary")).to_have_text(
        "7 total copies · 1 matched owned parts · 1 unresolved rows"
    )
    page.get_by_role("button", name="Cancel", exact=True).click()
    expect(page.locator("#inventory-count")).to_have_text("0 parts")
    for _ in range(2):
        page.locator("#backup-file").set_input_files(backup)
        page.get_by_role("button", name="Replace inventory").click()
        expect(page.locator("#inventory-count")).to_have_text("3 parts")
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    page.locator("#unresolved-count").click()
    expect(page.locator("#unresolved-list")).to_have_text("Unlisted test bit · bit × 4")
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    assert export_backup(page, tmp_path / "edited.json")["rows"] == [
        {**saved[0], "quantity": 4},
        {**saved[1], "unresolved": True},
    ]
    before = page.evaluate("(k) => localStorage.getItem(k)", KEY)
    invalid = {"format": "deck-scout-guest-inventory", "version": 1, "rows": [*saved, {}]}
    page.locator("#backup-file").set_input_files(
        {
            "name": "invalid.json",
            "mimeType": "application/json",
            "buffer": json.dumps(invalid).encode(),
        }
    )
    expect(page.locator("#inventory-feedback")).to_contain_text("Each inventory row")
    assert page.evaluate("(k) => localStorage.getItem(k)", KEY) == before
