import pytest
from playwright.sync_api import expect

from app.frontend import DIST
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


def assert_contrast(foreground, background, minimum=4.5):
    ink, surface = luminance(foreground), luminance(background)
    contrast = (max(ink, surface) + 0.05) / (min(ink, surface) + 0.05)
    assert contrast >= minimum, f"{foreground} on {background} gives {contrast:.2f}:1"


def assert_readable(control, background):
    assert_contrast(
        control.evaluate("el => getComputedStyle(el).color"),
        background.evaluate("el => getComputedStyle(el).backgroundColor"),
    )


def unsupported_colors(route):
    response = route.fetch()
    # Unknown functions survive in custom properties but fail as CSS colors.
    css = response.text().replace("light-dark(", "unsupported-color(")
    route.fulfill(response=response, body=css)


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
@pytest.mark.parametrize("width", [320, 375, 640, 768, 1024, 1440])
def test_preview_header(page, browser_app, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(browser_app + "/preview")
    header = page.get_by_role("banner")
    tabs = header.get_by_role("navigation", name="Primary sections")
    expect(tabs.get_by_role("link")).to_have_text(["Builder", "Blade Meta", "Combo Finder"])
    theme = header.get_by_role("combobox", name="Theme")
    account = header.get_by_role("button", name="Account", exact=True)
    expect(theme).to_be_in_viewport(ratio=1)
    expect(account).to_be_in_viewport(ratio=1)
    theme.select_option("dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    account.click(trial=True)
    assert (tabs.bounding_box()["y"] > account.bounding_box()["y"]) == (width < 1024)
    if width >= 1024:
        assert header.get_by_role("heading").bounding_box()["x"] < tabs.bounding_box()["x"]
    for link in tabs.get_by_role("link").all():
        background = link if link.get_attribute("aria-current") else page.locator("body")
        assert_readable(link, background)
    assert_no_overflow(page)


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_invalid_explorer_response_recovers(page, browser_app):
    page.route(
        "**/api/meta/blades?*", lambda route: route.fulfill(json={"blades": [None]}), times=1
    )
    page.goto(browser_app + "/preview#meta?window=all")
    expect(page.get_by_role("alert")).to_contain_text("invalid Explorer data")
    page.get_by_role("button", name="Retry").click()
    expect(page.get_by_role("link", name="Test blade 1")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_picker_ignores_blade_expansion_fields(page, browser_app):
    part = {
        "part_id": 1,
        "name": "Fixture",
        "role": "blade",
        "observation_count": 1,
        "distinct_events": 1,
        "top_combos": None,
    }
    page.route(
        "**/api/meta/parts?*",
        lambda route: route.fulfill(json={"role": "blade", "parts": [part]}),
    )
    page.goto(browser_app + "/preview#combos?blade_id=1")
    link = page.get_by_role("link", name="Fixture")
    expect(link).to_have_attribute("href", "#combos?part_id=1")
    expect(page.get_by_text("Top complete reported builds")).to_have_count(0)


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_navigation(page, browser_app):
    page.goto(browser_app + "/preview#meta?window=all")
    expect(page.get_by_role("link", name="Blade Meta")).to_have_attribute("aria-current", "page")
    page.get_by_role("link", name="Test blade 1").click()
    expect(page.get_by_role("heading", name="Blade Details")).to_be_visible()
    expect(page.get_by_role("link", name="Blade Meta")).to_have_attribute("aria-current", "page")
    page.get_by_role("link", name="Combo Finder").click()
    page.get_by_role("link", name="Test blade 1").click()
    expect(page.get_by_role("heading", name="Test blade 1")).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading", name="Test blade 1")).to_be_visible()
    page.get_by_role("link", name="Builder").click()
    expect(page.get_by_role("button", name="Search parts")).to_be_visible()
    page.go_back()
    expect(page.get_by_role("heading", name="Test blade 1")).to_be_visible()
    page.go_forward()
    expect(page.get_by_role("link", name="Builder")).to_have_attribute("aria-current", "page")


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
@pytest.mark.parametrize("route", ["#builder", "#meta?window=all", "#combos"])
def test_preview_skip_link(page, browser_app, route):
    page.goto(browser_app + "/preview" + route)
    page.keyboard.press("Tab")
    skip = page.get_by_role("link", name="Skip to workspace")
    expect(skip).to_be_focused()
    expect(skip).to_be_in_viewport()
    page.keyboard.press("Enter")
    expect(page.get_by_role("main")).to_be_focused()
    assert page.url.endswith(route)
    if route == "#builder":
        expect(page.get_by_role("main").get_by_role("heading").first).to_have_text("Inventory")
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Search parts")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("searchbox")).to_be_visible()


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_ranking_help(page, browser_app):
    page.goto(browser_app + "/preview#method")
    help_text = page.get_by_role("contentinfo").locator("summary")
    expect(help_text).to_have_text("How ranking works")
    expect(help_text).to_be_focused()
    explanation = page.get_by_text("Decks with more combos", exact=False)
    expect(explanation).to_be_visible()
    page.keyboard.press("Space")
    expect(explanation).to_be_hidden()
    page.keyboard.press("Enter")
    expect(explanation).to_be_visible()
    rulebook = page.get_by_role("link", name="WBO rulebook")
    assert rulebook.get_attribute("href") == page.evaluate(
        'JSON.parse(document.getElementById("rules-config").textContent).source_url'
    )
    page.get_by_role("link", name="Browse imported evidence").click()
    expect(page.get_by_role("heading", name="Synthetic event — not real evidence")).to_be_visible()
    assert page.url == browser_app + "/events"
    expect(page).to_have_title("Imported evidence · BeyBuilder")
    expect(page.get_by_role("link", name="Back to your collection")).to_have_attribute(
        "href", "/preview"
    )


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_evidence_recovery(page, browser_app):
    page.route("**/evidence", lambda route: route.fulfill(json={"eligible_events": 0}))
    page.route("**/evidence", lambda route: route.fulfill(json={"eligible_events": -1}), times=1)
    page.route("**/evidence", lambda route: route.abort(), times=1)
    page.goto(browser_app + "/preview")
    expect(page.get_by_role("alert")).to_contain_text("Evidence unavailable")
    retry = page.get_by_role("button", name="Retry evidence")
    retry.click()
    expect(page.get_by_role("alert")).to_contain_text("invalid evidence")
    retry.click()
    expect(page.get_by_role("link", name="Build lineups")).to_be_visible()
    expect(page.get_by_text("No eligible reports", exact=False)).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_hides_aggregate_totals(page, browser_app):
    page.route(
        "**/evidence",
        lambda route: route.fulfill(json={"eligible_events": 987654, "broader_events": 987655}),
    )
    page.goto(browser_app + "/preview")
    expect(page.get_by_role("link", name="Rank my lineups")).to_be_visible()
    for route in ["#builder", "#meta?window=all", "#combos?window=all"]:
        page.goto(browser_app + "/preview" + route)
        if route != "#builder":
            expect(page.get_by_role("link", name="Test blade 1")).to_be_visible()
        assert "98765" not in page.locator("body").inner_text()
        assert "98765" not in page.locator("body").aria_snapshot()


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("browser_app", ["preview"], indirect=True)
def test_preview_without_light_dark_support(page, browser_app):
    page.route("**/preview/assets/*.css", unsupported_colors)
    page.emulate_media(color_scheme="light", reduced_motion="reduce")
    page.goto(browser_app + "/preview")
    button = page.get_by_role("button", name="Search parts")
    expect(button).to_be_visible()
    expect(button).to_have_css("background-color", "rgb(6, 76, 239)")
    icon = button.locator("svg")
    assert_contrast(
        icon.evaluate("el => getComputedStyle(el).stroke"),
        button.evaluate("el => getComputedStyle(el).backgroundColor"),
        minimum=3,
    )
    button.click()
    search = page.get_by_role("searchbox", name="Search parts")
    expect(search).to_be_visible()
    search.fill("Test blade 1")
    card = page.get_by_role("listitem")
    expect(card).to_have_text("Test blade 1Blade")
    assert_readable(card.locator("h2"), card)
    assert_readable(card.locator("p"), card)


def test_builder_without_light_dark_support(page, browser_app, inventory_csv):
    page.route("**/static/style.css", unsupported_colors)
    page.emulate_media(color_scheme="dark")
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    panel = page.locator(".collection")
    expect(panel).to_have_css("background-color", "rgb(255, 254, 250)")
    expect(panel).to_have_css("border-top-color", "rgb(221, 223, 213)")
    for selector in ("#nav-builder", "#build-button"):
        control = page.locator(selector)
        expect(control).to_have_css("background-color", "rgb(23, 79, 66)")
        assert_readable(control, control)
    quantity = page.locator(".part-row.owned .quantity").first
    expect(quantity.locator("input")).to_have_value("1")
    assert_readable(quantity.locator("input"), quantity)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_explorer_retry_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme, reduced_motion="reduce")

    def fail_once(pattern):
        page.route(
            pattern,
            lambda route: route.fulfill(status=503, json={"detail": "Temporary outage"}),
            times=1,
        )

    def check_retry(label):
        retry = page.get_by_role("button", name=label, exact=True)
        expect(retry).to_be_visible()
        notice = retry.locator("..")
        assert_readable(notice, notice)
        assert_readable(retry, notice)
        retry.hover()
        assert_readable(retry, retry)
        retry.click()

    fail_once("**/api/meta/blades?*")
    page.goto(browser_app + "#meta")
    check_retry("Retry Meta")
    page.locator(".meta-row-btn").first.click()
    fail_once("**/api/meta/blades/*")
    page.locator(".meta-details-link").first.click()
    check_retry("Retry Blade details")
    expect(page.locator(".blade-trend-card")).to_be_visible()

    fail_once("**/api/meta/parts?role=blade&*")
    fail_once("**/api/meta/parts?role=ratchet&*")
    page.goto(browser_app + "#combos")
    check_retry("Retry filters")
    check_retry("Retry parts")
    expect(page.locator("#combo-filter-ratchet")).to_be_enabled()
    fail_once("**/api/meta/combos?*")
    page.locator(".combo-picker-item").first.click()
    check_retry("Retry Combo Finder")
    expect(page.locator(".combo-result-card").first).to_be_visible()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_hover_and_selection_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme, reduced_motion="reduce")
    page.goto(browser_app)
    for selector in ("#import-csv", ".tab-link.is-active", ".pill-button.is-active"):
        control = page.locator(selector).first
        control.hover()
        assert_readable(control, control)
    selection = page.locator("#collection-title").evaluate(
        """el => {
            const style = getComputedStyle(el, "::selection")
            return [style.color, style.backgroundColor]
        }"""
    )
    assert_contrast(*selection)


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("browser_app", ["assemblies"], indirect=True)
def test_catalog_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    hero = page.locator(".orbit-core")
    assert_readable(hero, hero)
    label = page.locator("#catalog .part-name small").first
    expect(label).to_be_visible()
    assert_readable(label, page.locator(".collection"))
    bit = page.locator(".part-row").filter(has_text="Test bit 1").locator("svg")
    assert_contrast(
        bit.locator("text").evaluate("el => getComputedStyle(el).fill"),
        bit.locator("rect").evaluate("el => getComputedStyle(el).fill"),
    )
    page.locator("#load-sample").click()
    expect(page.locator("#preview-consent")).to_be_checked()
    page.locator("#build-button").click()
    tag = page.locator(".evidence-tag:not(.reported)").first
    expect(tag).to_be_visible()
    assert_readable(tag, tag)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_search_placeholder_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    for selector in ("#part-search", "#combo-part-search"):
        search = page.locator(selector)
        assert_contrast(
            search.evaluate("el => getComputedStyle(el, '::placeholder').color"),
            search.evaluate("el => getComputedStyle(el).backgroundColor"),
        )


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_noscript_contrast(browser, browser_app, scheme):
    page = browser.new_page(java_script_enabled=False, color_scheme=scheme)
    try:
        page.goto(browser_app)
        notice = page.locator(".noscript")
        expect(notice).to_be_visible()
        assert_readable(notice, notice)
    finally:
        page.close()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("browser_app", ["assemblies"], indirect=True)
def test_lineup_contrast(page, browser_app, assembly_snapshot, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    csv = "Item,Type,Qty\n" + "\n".join(
        f"{p['name']},{p['kind']},{2 if p['kind'] == 'lockChip' else 1}"
        for p in assembly_snapshot["parts"]
    )
    import_csv(page, csv)
    page.locator("#build-button").click()
    lineup = page.locator(".result-card").first
    chip = lineup.locator(".bey-comp-chip").first
    expect(chip).to_be_visible()
    assert_readable(chip.locator(".bey-comp-text"), chip)
    heading = lineup.locator(".result-heading")
    assert_readable(heading.locator("h3"), heading)
    assert_readable(heading.locator("span"), heading)
    slot = lineup.locator(".bey-slot-badge").first
    assert_readable(slot, slot)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_combo_picker_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app + "#combos")
    item = page.locator(".combo-picker-item").first
    item.hover()
    assert_readable(item.locator("strong"), item)
    assert_readable(item.locator("small"), item)
    item.click()
    selected = page.locator(".combo-picker-item.is-selected")
    expect(selected).to_be_visible()
    page.mouse.move(0, 0)
    assert_readable(selected.locator("strong"), selected)
    assert_readable(selected.locator("small"), selected)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_meta_row_hover_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app + "#meta")
    row = page.locator(".meta-row-btn").first
    row.hover()
    assert_readable(row.locator(".meta-blade-name"), row)
    assert_readable(row.locator(".meta-blade-sub"), row)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_inspection_row_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    page.locator("#nav-combos").click()
    page.locator("#combo-part-search").fill("Test blade 1")
    page.locator(".combo-picker-item").click()
    page.locator(".combo-result-card .inspect-build-button").click()
    rows = page.locator(".inspection-part")
    expect(rows.locator(".inspection-status")).to_have_text(["Owned · 1", "Missing", "Missing"])
    for row in rows.all():
        assert_readable(row.locator(".part-name"), row)
        assert_readable(row.locator(".part-name small"), row)
        assert_readable(row.locator(".inspection-status"), row)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_expanded_explorer_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app + "#meta")
    card = page.locator(".meta-card").first
    card.locator(".meta-row-btn").click()
    drawer = card.locator(".meta-drawer")
    expect(drawer).to_be_visible()
    assert_readable(drawer.locator(".meta-drawer-title"), drawer)
    chip = drawer.locator(".meta-part-chip").first
    assert_readable(chip, chip)
    assert_readable(chip.locator("small"), chip)
    for link in drawer.locator(".meta-drawer-actions a").all():
        link.hover()
        assert_readable(link, link)
    page.locator("#nav-combos").click()
    page.locator(".combo-picker-item").first.click()
    chip = page.locator(".combo-result-card .meta-part-chip").first
    expect(chip).to_be_visible()
    assert_readable(chip, chip)
    assert_readable(chip.locator("small"), chip)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_storage_warning_contrast(page, browser_app, scheme):
    page.emulate_media(color_scheme=scheme)
    page.goto(browser_app)
    page.evaluate("() => { Storage.prototype.setItem = () => { throw new Error() } }")
    page.get_by_role("button", name="Add one Test blade 1", exact=True).click()
    toast = page.locator("#toast")
    expect(toast).to_be_visible()
    expect(toast).to_contain_text("Browser storage is unavailable")
    assert_readable(toast, toast)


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
