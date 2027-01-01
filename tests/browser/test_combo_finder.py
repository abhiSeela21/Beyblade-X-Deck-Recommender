import json
import socket
import threading
import time
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
import uvicorn
from playwright.sync_api import expect
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, ComboRecord, Component, Event, Observation
from app.domain.inventory import read_inventory
from app.frontend import DIST
from app.main import SAMPLE, create_app
from app.repository import catalog_part, import_inventory
from tests.browser.test_layout import assert_no_overflow
from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


def _add_part(
    session, kind: str, name: str, *, config: str = "conventional", meta: dict | None = None
):
    raw = {"Name": name, "Lifecycle": "available", **(meta or {})}
    if kind == "blade" and "System" not in raw:
        raw["System"] = "CX" if config == "modular" else ("UXE" if config == "integrated" else "UX")
    if kind == "blade" and "RatchetIntegrated" not in raw:
        raw["RatchetIntegrated"] = config == "integrated"
    if kind == "blade" and "SimpleRatchetsOnly" not in raw:
        raw["SimpleRatchetsOnly"] = config == "simple_only"
    if kind == "ratchet" and "Simple" not in raw:
        raw["Simple"] = config == "simple"
    if kind == "bit" and "Combined" not in raw:
        raw["Combined"] = config == "combined"
    if kind == "lockChip" and "LockChipClass" not in raw:
        raw["LockChipClass"] = "standard"
    return catalog_part(
        session,
        kind,
        name,
        configuration=config,
        source="wbo",
        external_id=f"{kind}:{name.lower()}",
        aliases=(meta or {}).get("Aliases"),
        raw=raw,
    )


def _add_combo(session, key: str, role_parts: list[tuple[str, object]]) -> ComboRecord:
    combo = ComboRecord(composition_key=key)
    session.add(combo)
    session.flush()
    for role, part in role_parts:
        session.add(Component(combo_id=combo.id, role=role, part_id=part.id))
    session.flush()
    return combo


@pytest.fixture
def combo_browser_app(tmp_path, request):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'combo_browser.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as session:
        import_inventory(session, read_inventory(SAMPLE.read_text()))

        b_rod = _add_part(
            session, "blade", "WizardRod", meta={"System": "UX", "Aliases": ["Wand Wizard"]}
        )
        b_glory = _add_part(
            session, "blade", "GloryValkyrie", config="integrated", meta={"System": "UXE"}
        )
        b_blast = _add_part(session, "blade", "Blast", config="modular", meta={"System": "CX"})
        b_zero = _add_part(session, "blade", "ZeroEvidenceBlade", meta={"System": "BX"})
        lc_peg = _add_part(session, "lockChip", "Pegasus", config="modular")
        ab_wheel = _add_part(session, "assistBlade", "Wheel", config="modular")
        r_160 = _add_part(session, "ratchet", "1-60")
        r_760 = _add_part(session, "ratchet", "7-60")
        bit_mt = _add_part(session, "bit", "Metal Taper")
        bit_r = _add_part(session, "bit", "Rush")
        extra_bits = [_add_part(session, "bit", f"ExtraBit{i:02d}") for i in range(1, 13)]

        # 12 complete builds for WizardRod to verify pagination (limit=10)
        rod_combos = [
            _add_combo(
                session, f"rod-160-x{i}", [("blade", b_rod), ("ratchet", r_160), ("bit", eb)]
            )
            for i, eb in enumerate(extra_bits, 1)
        ]
        c_glory = _add_combo(session, "glory-mt", [("blade", b_glory), ("bit", bit_mt)])
        c_cx = _add_combo(
            session,
            "peg-blast-wheel-760-r",
            [
                ("lockChip", lc_peg),
                ("blade", b_blast),
                ("assistBlade", ab_wheel),
                ("ratchet", r_760),
                ("bit", bit_r),
            ],
        )
        # Incomplete CX build: excluded from Combo Finder results
        c_cx_incomplete = _add_combo(
            session, "blast-760-r", [("blade", b_blast), ("ratchet", r_760), ("bit", bit_r)]
        )

        ev1 = Event(
            source="wbo",
            local_id="cf1",
            title="Combo Finder 3on3 #1",
            occurred_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/cf1",
            first_battle_type=1,
            configuration_source_url="https://example.com/cf1/post",
            combo_status="available",
        )
        ev2 = Event(
            source="wbo",
            local_id="cf2",
            title="Combo Finder Broader #2",
            occurred_at=datetime(2026, 12, 11, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/cf2",
            first_battle_type=2,
            configuration_source_url="https://example.com/cf2/post",
            combo_status="available",
        )
        session.add_all([ev1, ev2])
        session.flush()
        obs_list = []
        for idx, rc in enumerate(rod_combos, 1):
            obs_list.append(
                Observation(
                    event_id=ev1.id,
                    source_row_id=f"r{idx}",
                    combo_id=rc.id,
                    placement=1 if idx == 1 else 2,
                    first=True,
                )
            )
        # Extra observation on first rod combo so it ranks #1
        obs_list.append(
            Observation(
                event_id=ev1.id,
                source_row_id="r1b",
                combo_id=rod_combos[0].id,
                placement=1,
                first=True,
            )
        )
        obs_list.append(
            Observation(
                event_id=ev1.id,
                source_row_id="glory1",
                combo_id=c_glory.id,
                placement=1,
                first=True,
            )
        )
        obs_list.append(
            Observation(
                event_id=ev1.id, source_row_id="cx1", combo_id=c_cx.id, placement=2, first=True
            )
        )
        obs_list.append(
            Observation(
                event_id=ev1.id,
                source_row_id="cx_inc",
                combo_id=c_cx_incomplete.id,
                placement=3,
                first=True,
            )
        )
        obs_list.append(
            Observation(
                event_id=ev2.id, source_row_id="br1", combo_id=c_glory.id, placement=1, first=True
            )
        )
        session.add_all(obs_list)
        # Ensure b_zero stays in catalog with 0 observations
        assert b_zero.id is not None

    preview = getattr(request, "param", "") == "preview"
    server = uvicorn.Server(uvicorn.Config(create_app(factory, preview=preview), log_level="error"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert server.started, "Isolated browser application did not start."
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            engine.dispose()
            assert not thread.is_alive(), "Isolated browser application did not stop."


@pytest.mark.skipif(not (DIST / ".vite/manifest.json").exists(), reason="Build frontend first")
@pytest.mark.parametrize("combo_browser_app", ["preview"], indirect=True)
def test_preview_explorer_bookmarks(page, combo_browser_app):
    preview = combo_browser_app + "/preview"
    page.route("**/api/meta/parts?role=overBlade", lambda route: route.abort(), times=1)
    page.goto(preview + "#combos?role=cx&window=all")
    expect(page.get_by_role("alert")).to_contain_text("Check your connection")
    page.get_by_role("button", name="Retry").click()
    picker = page.get_by_role("main").get_by_role("link")
    expect(picker).to_have_count(2)
    expect(page.get_by_role("link", name="Pegasus")).to_be_visible()
    wheel = page.get_by_role("link", name="Wheel")
    wheel.click()
    expect(page.get_by_role("heading", name="Wheel")).to_be_visible()
    assert "role=assistBlade" in page.url
    expect(page.get_by_role("main")).to_contain_text("Blast Pegasus Wheel")
    page.go_back()
    expect(wheel).to_be_visible()
    page.go_forward()
    expect(page.get_by_role("heading", name="Wheel")).to_be_visible()

    page.goto(preview + "#combos?q=Wand-Wizard")
    expect(picker).to_have_count(1)
    expect(picker).to_contain_text("Wizard Rod")
    blade_id = parse_qs(picker.get_attribute("href").split("?")[1])["part_id"][0]
    page.goto(preview + f"#meta?window=all&blade_id={blade_id}")
    drawer = page.get_by_role("region", name="Reported builds for Wizard Rod")
    expect(drawer).to_contain_text("1-60")
    page.get_by_role("link", name="Hide builds").click()
    expect(drawer).to_have_count(0)
    page.go_back()
    expect(drawer).to_be_visible()


def test_combo_finder_picker_filters_pagination_and_layouts(page, combo_browser_app):
    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(combo_browser_app + "#combos")
    expect(page.locator("#combos-view")).to_be_visible()
    expect(page.locator("#combo-status")).to_contain_text("Select a physical part")
    assert_no_overflow(page)

    # Search picker by alias ("Wand Wizard") and verify zero-evidence part is listed too
    search = page.get_by_role("searchbox", name="Search Combo Finder parts")
    search.fill("ZeroEvidence")
    expect(page.locator(".combo-picker-item")).to_contain_text("ZeroEvidenceBlade")
    expect(page.locator(".combo-picker-item")).to_contain_text("0 obs")
    search.fill("Wand Wizard")
    expect(page.locator(".combo-picker-item")).to_have_count(1)
    page.locator(".combo-picker-item").first.click()

    # Pagination: 12 matching builds -> Showing 1–10 of 12, then 11–12 of 12
    expect(page.locator("#combo-page-info")).to_have_text("Showing 1–10 of 12 matching builds")
    expect(page.locator(".combo-result-card")).to_have_count(10)
    expect(page.locator("#combo-prev")).to_be_disabled()
    page.get_by_role("button", name="Next").click()
    expect(page.locator("#combo-page-info")).to_have_text("Showing 11–12 of 12 matching builds")
    expect(page.locator(".combo-result-card")).to_have_count(2)
    expect(page.locator("#combo-next")).to_be_disabled()

    # Secondary bit filter narrows to 1 build
    page.get_by_label("Filter by bit").select_option(label="ExtraBit01 (2 obs)")
    expect(page.locator(".combo-result-card")).to_have_count(1)
    expect(page.locator("#combo-denominator")).to_have_text("2")
    page.get_by_label("Filter by bit").select_option("")

    # CX parts tab combines lockChip/overBlade/assistBlade and shows complete CX layout only
    page.get_by_role("button", name="CX parts").click()
    search.fill("Wheel")
    expect(page.locator(".combo-picker-item")).to_contain_text("Wheel")
    page.locator(".combo-picker-item").first.click()
    expect(page.locator(".combo-result-card")).to_have_count(1)
    expect(page.locator(".combo-result-card").first).to_contain_text("CX MODULAR")
    expect(page.locator(".combo-result-card").first).to_contain_text("Pegasus")
    expect(page.locator("#combo-denominator-note")).to_contain_text("excluded incomplete: 1")
    assert_no_overflow(page)

    # Integrated blade layout preserves 2-part assembly without fabricating a ratchet
    page.get_by_role("button", name="Blade", exact=True).click()
    search.fill("GloryValkyrie")
    page.locator(".combo-picker-item").first.click()
    glory_card = page.locator(".combo-result-card").first
    expect(glory_card).to_contain_text("INTEGRATED")
    expect(glory_card).not_to_contain_text("Ratchet")
    expect(glory_card).to_contain_text("1 obs")

    # Switching dataset to broader includes non-3on3 report (2 obs)
    page.get_by_label("Combo Finder dataset").select_option("broader")
    expect(page.locator("#combo-dataset-badge")).to_have_text("BROADER X REPORTS")
    expect(page.locator("#combo-denominator")).to_have_text("2")
    evidence = page.locator(".combo-result-card .report-evidence")
    evidence.locator("summary").click()
    expect(evidence.get_by_role("link", name="Combo Finder 3on3 #1", exact=False)).to_have_text(
        "Combo Finder 3on3 #1 · 2026-12-10 · WBO"
    )
    expect(evidence.get_by_role("listitem").filter(has_text="First stage (3on3)")).to_be_visible()
    expect(
        evidence.get_by_role("listitem").filter(has_text="First stage (non-3on3)")
    ).to_be_visible()
    expect(evidence.get_by_role("link", name="Stage format source").last).to_have_attribute(
        "href", "https://example.com/cf2/post"
    )
    assert_no_overflow(page)


def test_combo_finder_deeplink_states_and_inventory_preservation(page, browser_app, inventory_csv):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    expect(page.locator("#inventory-count")).to_have_text("9 parts")

    # Navigate to Blade Meta -> deep link into Combo Finder
    page.get_by_role("link", name="Blade Meta").click()
    expect(page.locator(".meta-card")).to_have_count(3)
    page.locator(".meta-card").first.locator(".meta-row-btn").click()
    page.locator(".meta-card").first.locator(".meta-combo-link").click()
    assert urlsplit(page.url).fragment.startswith("combos?part_id=")
    expect(page.locator("#combos-view")).to_be_visible()
    expect(page.locator(".combo-result-card").first).to_be_visible()

    # Empty state when switching secondary ratchet to non-matching option
    page.route(
        "**/api/meta/combos*",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=(
                '{"dataset":"eligible","dataset_label":"Eligible 3on3 reports","window":"1m",'
                '"sort":"observations","filters":{"part_id":1,"role":"blade",'
                '"ratchet_id":null,"bit_id":null},'
                '"part":{"part_id":1,"role":"blade","name":"Test blade 1",'
                '"normalized_name":"testblade1",'
                '"configuration":"conventional","system":"BX","aliases":[]},'
                '"anchor_date":"2026-12-10","window_start":"2026-11-10","window_end":"2026-12-10",'
                '"dataset_observations":3,"dataset_distinct_events":1,"complete_observations":3,'
                '"excluded_incomplete_observations":0,"denominator_observations":0,'
                '"distinct_events":0,'
                '"total_combos":0,"limit":10,"offset":0,"has_more":false,"combos":[],'
                '"denominator_definition":"Complete matching observations.",'
                '"coverage":{"scope":"All imported X events","total_events":1,'
                '"by_status":{"available":1},'
                '"by_source":{"wbo":{"available":1}},"window_events":1,"window_sources":["wbo"]}}'
            ),
        ),
    )
    page.get_by_label("Combo Finder date window").select_option("12m")
    expect(page.locator("#combo-list .meta-empty-card")).to_contain_text(
        "No complete matching builds"
    )
    page.unroute("**/api/meta/combos*")

    # Error state and retry
    page.route(
        "**/api/meta/combos*",
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body='{"detail":"Database unavailable. Retry later."}',
        ),
    )
    page.get_by_label("Combo Finder date window").select_option("all")
    expect(page.locator("#combo-status .notice.error")).to_contain_text("Database unavailable")
    page.unroute("**/api/meta/combos*")
    page.get_by_role("button", name="Retry Combo Finder").click()
    expect(page.locator(".combo-result-card").first).to_be_visible()

    # Back to builder -> inventory preserved and recommendations still work
    page.get_by_role("link", name="Inventory & Deck Builder").click()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)


def test_role_change_discards_pending_combo_results(page, combo_browser_app):
    page.goto(combo_browser_app + "#combos")
    search = page.get_by_role("searchbox", name="Search Combo Finder parts")
    search.fill("Wand Wizard")
    expect(page.locator(".combo-picker-item")).to_have_count(1)
    pending = []
    page.route("**/api/meta/combos?*", lambda route: pending.append((route, route.fetch())))
    page.locator(".combo-picker-item").click()
    expect(page.locator("#combo-list")).to_have_attribute("aria-busy", "true")
    page.get_by_role("button", name="Ratchet", exact=True).click()
    expect(page.locator("#combo-status")).to_contain_text("Select a physical part")
    assert len(pending) == 1
    route, held_response = pending.pop()
    with page.expect_response(lambda response: "/api/meta/combos?" in response.url) as released:
        route.fulfill(response=held_response)
    released.value.finished()
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    expect(page.locator(".combo-result-card")).to_have_count(0)
    expect(page.locator("#combo-selected-label")).to_have_text("Choose a part")
    expect(page.locator("#combo-list")).to_have_attribute("aria-busy", "false")


def test_picker_search_cannot_resurrect_previous_role_during_load_or_error(page, combo_browser_app):
    page.goto(combo_browser_app + "#combos")
    expect(page.locator(".combo-picker-item").first).to_be_visible()
    pending = []
    page.route("**/api/meta/parts?role=ratchet&*", lambda route: pending.append(route))
    page.get_by_role("button", name="Ratchet", exact=True).click()
    search = page.get_by_role("searchbox", name="Search Combo Finder parts")
    search.fill("Wand Wizard")
    expect(page.locator(".combo-picker-item")).to_have_count(0)
    expect(page.locator("#combo-picker-list")).to_contain_text("Loading parts")
    assert pending
    for route in pending:
        route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')
    expect(page.get_by_role("button", name="Retry parts")).to_be_visible()
    search.fill("Wizard")
    expect(page.get_by_role("button", name="Retry parts")).to_be_visible()
    expect(page.locator(".combo-picker-item")).to_have_count(0)
    page.unroute("**/api/meta/parts?role=ratchet&*")
    search.fill("")
    page.get_by_role("button", name="Retry parts").click()
    expect(page.locator(".combo-picker-item").first).to_contain_text("1-60")


def test_meta_link_clears_previous_search_and_secondary_filters(page, combo_browser_app):
    page.goto(combo_browser_app + "#combos")
    search = page.get_by_role("searchbox", name="Search Combo Finder parts")
    search.fill("Wand Wizard")
    page.locator(".combo-picker-item").first.click()
    page.get_by_label("Filter by ratchet").select_option(label="1-60 (13 obs)")
    page.get_by_role("link", name="Blade Meta", exact=True).click()
    glory = page.locator(".meta-card").filter(has_text="Glory")
    glory.locator(".meta-row-btn").click()
    glory.locator(".meta-combo-link").click()
    expect(page.get_by_label("Filter by ratchet")).to_have_value("")
    expect(page.get_by_label("Filter by bit")).to_have_value("")
    expect(search).to_have_value("")
    expect(page.locator(".combo-result-card")).to_have_count(1)
    expect(page.locator(".combo-result-card")).to_contain_text("INTEGRATED")
    expect(page.locator(".combo-result-card .meta-part-chip")).to_have_count(2)


def test_secondary_filter_failure_is_visible_and_retryable(page, combo_browser_app):
    page.route(
        "**/api/meta/parts?role=bit&*",
        lambda route: route.fulfill(
            status=503, content_type="application/json", body='{"detail":"Unavailable"}'
        ),
    )
    page.goto(combo_browser_app + "#combos")
    expect(page.locator(".combo-picker-item").first).to_be_visible()
    expect(page.get_by_role("button", name="Retry filters")).to_be_visible()
    expect(page.get_by_label("Filter by bit")).to_be_disabled()
    page.unroute("**/api/meta/parts?role=bit&*")
    page.get_by_role("button", name="Retry filters").click()
    expect(page.get_by_label("Filter by bit")).to_be_enabled()
    expect(page.get_by_label("Filter by bit").locator("option")).not_to_have_count(1)


def test_combo_small_shares_remain_proportional(page, combo_browser_app):
    def small_share(route):
        response = route.fetch()
        data = response.json()
        data["combos"][0]["share_pct"] = 0.5
        route.fulfill(response=response, body=json.dumps(data))

    page.route("**/api/meta/combos?*", small_share)
    page.goto(combo_browser_app + "#combos")
    page.get_by_role("searchbox", name="Search Combo Finder parts").fill("Wand Wizard")
    page.locator(".combo-picker-item").first.click()
    card = page.locator(".combo-result-card").first
    expect(card.locator(".meta-combo-stats")).to_contain_text("0.5%")
    expect(card.locator(".meta-bar-fill")).to_have_attribute("style", "width: 0.5%;")


@pytest.mark.parametrize("browser_app", ["assemblies", "simple"], indirect=True)
def test_inspect_reported_assemblies_by_exact_component_id(page, browser_app, request):
    simple = request.node.callspec.params["browser_app"] == "simple"
    if simple:
        csv = "ClockMirage,Blade,1\n9-65,Ratchet,2\n"
        builds = [
            ("ClockMirage", ["blade", "ratchet", "bit"], ["Owned · 1", "Owned · 2", "Missing"]),
        ]
    else:
        csv = "BulletGriffon,Blade,1\nDran,Lock Chip,2\nWheel,Assist Blade,1\n"
        builds = [
            ("BulletGriffon", ["blade", "bit"], ["Owned · 1", "Missing"]),
            (
                "Brave",
                ["blade", "lockChip", "assistBlade", "ratchet", "bit"],
                ["Missing", "Owned · 2", "Missing", "Missing", "Missing"],
            ),
            (
                "Blitz",
                ["blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit"],
                ["Missing", "Owned · 2", "Missing", "Owned · 1", "Missing", "Missing"],
            ),
        ]
    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(browser_app)
    import_csv(page, "Item,Type,Qty\n" + csv)
    blade_ids = {
        part["name"]: part["id"]
        for part in page.request.get(f"{browser_app}/parts").json()["parts"]
        if part["kind"] == "blade"
    }
    storage = "() => localStorage.getItem('deck-scout-inventory-v1')"
    saved = page.evaluate(storage)
    for name, roles, ownership in builds:
        page.get_by_role("link", name="Combo Finder", exact=True).click()
        page.get_by_role("searchbox", name="Search Combo Finder parts").fill(name)
        picker = page.locator(".combo-picker-item")
        expect(picker).to_have_count(1)
        with page.expect_response(f"**/api/meta/combos?part_id={blade_ids[name]}&*") as response:
            picker.click()
        [combo] = response.value.json()["combos"]
        page.get_by_role("button", name=f"Inspect {combo['label']} in Builder").click()
        expect(page.get_by_role("heading", name=combo["label"], exact=True)).to_be_focused()
        rows = page.get_by_role("region", name="Inspected build components").locator(
            ".inspection-part"
        )
        assert rows.evaluate_all("(rows) => rows.map(row => Number(row.dataset.partId))") == [
            component["part_id"] for component in combo["components"]
        ]
        assert rows.evaluate_all("(rows) => rows.map(row => row.dataset.role)") == roles
        expect(rows.locator(".inspection-status")).to_have_text(ownership)
        expect(page.locator("#owned-only")).to_be_hidden()
        assert page.evaluate(storage) == saved
        assert_no_overflow(page)
        if simple:
            expect(rows.nth(0)).to_contain_text("Blade · Simple only")
            expect(rows.nth(1)).to_contain_text("Ratchet · Simple")


def test_inspection_preserves_inventory_filters_and_recommendations(
    page, browser_app, inventory_csv
):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    page.get_by_role("searchbox", name="Search parts", exact=True).fill("Test blade 3")
    page.get_by_role("button", name="Blades (3)", exact=True).click()
    storage = "() => localStorage.getItem('deck-scout-inventory-v1')"
    saved = page.evaluate(storage)

    with page.expect_response("**/recommendations") as before:
        page.get_by_role("button", name="Rank my lineups").click()
    original = before.value.json()
    assert original["status"] == "ok"
    expect(page.locator(".result-card")).to_have_count(3)

    page.get_by_role("link", name="Combo Finder", exact=True).click()
    page.get_by_role("searchbox", name="Search Combo Finder parts").fill("Test blade 1")
    page.locator(".combo-picker-item").click()
    page.get_by_role(
        "button", name="Inspect Test blade 1 Test ratchet 1 Test bit 1 in Builder"
    ).click()
    expect(page.locator(".inspection-part .inspection-status")).to_have_text(["Owned · 1"] * 3)
    expect(page.locator(".result-card")).to_have_count(3)
    assert page.evaluate(storage) == saved

    page.go_back()
    expect(page.locator("#combos-view")).to_be_visible()
    page.go_forward()
    expect(page.get_by_role("region", name="Inspected build components")).to_be_visible()
    page.get_by_role("button", name="Back to full inventory").click()
    expect(page.locator("#owned-only")).to_be_checked()
    expect(page.get_by_role("searchbox", name="Search parts", exact=True)).to_have_value(
        "Test blade 3"
    )
    expect(page.get_by_role("button", name="Blades (3)", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.get_by_role("spinbutton", name="Test blade 3 quantity")).to_have_value("1")
    assert page.evaluate(storage) == saved

    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    assert page.evaluate(storage) == saved
    with page.expect_response("**/recommendations") as after:
        page.get_by_role("button", name="Rank my lineups").click()
    reranked = after.value.json()
    assert reranked["lineups"] == original["lineups"]
    assert reranked["scoring_version"] == original["scoring_version"]


def test_combo_bookmark_restores_filters_selection_and_page(page, combo_browser_app):
    parts = page.request.get(f"{combo_browser_app}/parts").json()["parts"]
    rod = next(part for part in parts if part["kind"] == "blade" and part["name"] == "Wizard Rod")
    page.goto(f"{combo_browser_app}#combos")
    search = page.get_by_role("searchbox", name="Search Combo Finder parts")
    search.fill("Wand Wizard")
    page.locator(".combo-picker-item").click()
    page.get_by_label("Combo Finder dataset").select_option("broader")
    page.get_by_label("Combo Finder date window").select_option("all")
    page.locator("[data-combo-sort=events]").click()
    ratchet = page.get_by_label("Filter by ratchet")
    ratchet.select_option(label="1-60 (13 obs)")
    page.get_by_role("button", name="Next →", exact=True).click()
    expect(page.locator("#combo-page-info")).to_have_text("Showing 11–12 of 12 matching builds")
    bookmark = page.url
    query = parse_qs(urlsplit(bookmark).fragment.split("?", 1)[1])
    assert query == {
        "dataset": ["broader"],
        "window": ["all"],
        "sort": ["events"],
        "part_id": [str(rod["id"])],
        "ratchet_id": [ratchet.input_value()],
        "page": ["2"],
        "q": ["Wand Wizard"],
    }

    page.reload()
    expect(page.get_by_label("Combo Finder dataset")).to_have_value("broader")
    expect(page.get_by_label("Combo Finder date window")).to_have_value("all")
    expect(page.locator("[data-combo-sort=events]")).to_have_attribute("aria-pressed", "true")
    expect(ratchet).to_have_value(query["ratchet_id"][0])
    expect(search).to_have_value("Wand Wizard")
    expect(page.locator(".combo-picker-item")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#combo-page-info")).to_have_text("Showing 11–12 of 12 matching builds")
    expect(page.locator(".combo-result-card")).to_have_count(2)

    bit = page.get_by_label("Filter by bit")
    bit.select_option(label="ExtraBit01 (2 obs)")
    expect(page.locator(".combo-result-card")).to_have_count(1)
    expect(page.locator(".combo-result-card")).to_contain_text("ExtraBit01")
    bit_bookmark = page.url
    assert "bit_id=" in bit_bookmark and "page=" not in bit_bookmark
    page.go_back()
    expect(page).to_have_url(bookmark)
    expect(bit).to_have_value("")
    expect(page.locator("#combo-page-info")).to_have_text("Showing 11–12 of 12 matching builds")
    page.go_forward()
    expect(page).to_have_url(bit_bookmark)
    expect(bit).not_to_have_value("")
    expect(page.locator(".combo-result-card")).to_contain_text("ExtraBit01")
    page.reload()
    expect(bit).not_to_have_value("")
    expect(page.locator(".combo-result-card")).to_contain_text("ExtraBit01")

    page.goto(bookmark.replace("page=2", "page=999"))
    expect(page).to_have_url(bookmark)
    expect(page.locator("#combo-page-info")).to_have_text("Showing 11–12 of 12 matching builds")


def test_combo_bookmark_cx_role_and_unavailable_filter_recovery(page, combo_browser_app):
    parts = page.request.get(f"{combo_browser_app}/parts").json()["parts"]
    wheel = next(
        part for part in parts if part["kind"] == "assistBlade" and part["name"] == "Wheel"
    )
    bookmark = f"{combo_browser_app}/#combos?role=assistBlade&part_id={wheel['id']}"
    page.goto(f"{bookmark}&ratchet_id=2147483647")
    ratchet = page.get_by_label("Filter by ratchet")
    expect(ratchet).to_have_value("2147483647")
    expect(page.locator("#combo-status .error")).to_contain_text("unknown part")
    expect(page.locator("[data-role-tab=cx]")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".combo-picker-item.is-selected")).to_contain_text("Wheel")
    ratchet.select_option("")
    expect(page).to_have_url(bookmark)
    expect(page.locator(".combo-result-card")).to_contain_text("CX MODULAR")
    page.go_back()
    expect(ratchet).to_have_value("2147483647")
    expect(page.locator("#combo-status .error")).to_contain_text("unknown part")

    page.goto(f"{combo_browser_app}#combos?role=typo&part_id=-1&window=2m&sort=invalid")
    expect(page.get_by_label("Combo Finder date window")).to_have_value("1m")
    expect(page.locator("[data-role-tab=blade]")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("[data-combo-sort=observations]")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#combo-status")).to_contain_text("Select a physical part")
