import json
import socket
import threading
import time
from datetime import UTC, datetime

import pytest
import uvicorn
from playwright.sync_api import expect
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, ComboRecord, Component, Event, Observation, PartRecord
from app.domain.inventory import read_inventory
from app.main import SAMPLE, create_app
from app.repository import catalog_part, import_inventory
from tests.browser.test_layout import assert_no_overflow
from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


def _add_part(
    session, kind: str, name: str, *, config: str = "conventional", meta: dict | None = None
):
    return catalog_part(
        session,
        kind,
        name,
        configuration=config,
        aliases=(meta or {}).get("Aliases"),
        raw=meta,
    )


def _add_combo(session, key: str, role_parts: list[tuple[str, PartRecord]]) -> ComboRecord:
    combo = ComboRecord(composition_key=key)
    session.add(combo)
    session.flush()
    for role, part in role_parts:
        session.add(Component(combo_id=combo.id, role=role, part_id=part.id))
    session.flush()
    return combo


@pytest.fixture
def meta_browser_app(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'meta_browser.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as session:
        import_inventory(session, read_inventory(SAMPLE.read_text()))

        b_glory = _add_part(
            session, "blade", "GloryValkyrie", config="integrated", meta={"System": "UXE"}
        )
        b_blast = _add_part(session, "blade", "Blast", config="modular", meta={"System": "CX"})
        b_rod = _add_part(
            session,
            "blade",
            "WizardRod",
            meta={"System": "UX", "Aliases": ["Wand Wizard"]},
        )
        b_shark = _add_part(session, "blade", "SharkScale", meta={"System": "UX"})
        lc_peg = _add_part(session, "lockChip", "Pegasus", config="modular")
        ab_wheel = _add_part(session, "assistBlade", "Wheel", config="modular")
        r_160 = _add_part(session, "ratchet", "1-60")
        r_360 = _add_part(session, "ratchet", "3-60")
        r_760 = _add_part(session, "ratchet", "7-60")
        bit_mt = _add_part(session, "bit", "Metal Taper")
        bit_r = _add_part(session, "bit", "Rush")
        bit_h = _add_part(session, "bit", "Hexa")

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
        # Incomplete CX build: counts in blade total, omitted from top_combos
        c_cx_incomplete = _add_combo(
            session, "blast-760-r", [("blade", b_blast), ("ratchet", r_760), ("bit", bit_r)]
        )
        c_rod = _add_combo(
            session, "rod-160-h", [("blade", b_rod), ("ratchet", r_160), ("bit", bit_h)]
        )
        c_shark = _add_combo(
            session, "shark-360-r", [("blade", b_shark), ("ratchet", r_360), ("bit", bit_r)]
        )

        ev_recent = Event(
            source="wbo",
            local_id="m1",
            title="Recent 3on3 Event",
            occurred_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/m1",
            first_battle_type=1,
            configuration_source_url="https://example.com/m1/post",
            combo_status="available",
        )
        ev_older = Event(
            source="wbo",
            local_id="m2",
            title="Older 3on3 Event",
            occurred_at=datetime(2026, 10, 1, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/m2",
            first_battle_type=1,
            configuration_source_url="https://example.com/m2/post",
            combo_status="available",
        )
        ev_broader = Event(
            source="wbo",
            local_id="m3",
            title="Non-3on3 Broader Event",
            occurred_at=datetime(2026, 12, 11, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/m3",
            first_battle_type=2,
            configuration_source_url="https://example.com/m3/post",
            combo_status="available",
        )
        session.add_all([ev_recent, ev_older, ev_broader])
        session.flush()
        session.add_all(
            [
                Observation(
                    event_id=ev_recent.id,
                    source_row_id="1",
                    combo_id=c_glory.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev_recent.id,
                    source_row_id="2",
                    combo_id=c_cx.id,
                    placement=2,
                    first=True,
                ),
                Observation(
                    event_id=ev_recent.id,
                    source_row_id="3",
                    combo_id=c_cx_incomplete.id,
                    placement=3,
                    first=True,
                ),
                Observation(
                    event_id=ev_older.id,
                    source_row_id="1",
                    combo_id=c_rod.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev_older.id,
                    source_row_id="2",
                    combo_id=c_rod.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev_broader.id,
                    source_row_id="1",
                    combo_id=c_shark.id,
                    placement=1,
                    first=True,
                ),
            ]
        )

    server = uvicorn.Server(uvicorn.Config(create_app(factory), log_level="error"))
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


def test_tab_hash_navigation_preserves_inventory_and_builder(page, browser_app, inventory_csv):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    expect(page.locator("#inventory-count")).to_have_text("9 parts")

    page.get_by_role("link", name="Blade Meta").click()
    assert page.url.endswith("#meta")
    expect(page.locator("#meta-view")).to_be_visible()
    expect(page.locator("#builder-view")).to_be_hidden()
    expect(page.locator(".meta-card")).to_have_count(3)

    page.get_by_role("link", name="Inventory & Deck Builder").click()
    assert page.url.endswith("#builder")
    expect(page.locator("#builder-view")).to_be_visible()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    expect(page.get_by_role("spinbutton", name="Test blade 1 quantity", exact=True)).to_have_value(
        "1"
    )

    page.get_by_role("button", name="Rank my lineups").click()
    expect(page.locator(".result-card")).to_have_count(3)

    # Direct hash navigation loads Meta immediately without altering saved inventory
    page.goto(browser_app + "#meta")
    expect(page.locator("#meta-view")).to_be_visible()
    expect(page.locator(".meta-card")).to_have_count(3)
    page.get_by_role("link", name="Inventory & Deck Builder").click()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")


def test_meta_filters_sorting_integrated_cx_drawers_and_sprites(page, meta_browser_app):
    page.set_viewport_size({"width": 375, "height": 900})
    page.goto(meta_browser_app + "#meta")
    expect(page.locator("#meta-date-bounds")).to_have_text(
        "2026-11-10 – 2026-12-10 (anchor 2026-12-10)"
    )
    expect(page.locator("#meta-denominator")).to_have_text("3")
    expect(page.locator("#meta-events-count")).to_have_text("1")
    expect(page.locator("#meta-coverage-label")).to_contain_text("3 total")
    assert_no_overflow(page)

    cards = page.locator(".meta-card")
    expect(cards).to_have_count(2)
    expect(cards.nth(0)).to_contain_text("Blast")
    expect(cards.nth(0)).to_contain_text("66.7%")
    expect(cards.nth(1)).to_contain_text("GloryValkyrie")
    expect(cards.nth(1)).to_contain_text("33.3%")
    expect(cards.nth(0).locator(".meta-row-btn .part-sprite svg")).to_have_count(1)

    # Expand GloryValkyrie: integrated two-part build without fabricated ratchet
    cards.nth(1).locator(".meta-row-btn").click()
    expect(cards.nth(1).locator(".meta-row-btn")).to_have_attribute("aria-expanded", "true")
    glory_drawer = cards.nth(1).locator(".meta-drawer")
    expect(glory_drawer).to_be_visible()
    expect(glory_drawer).to_contain_text("INTEGRATED")
    expect(glory_drawer).to_contain_text("GloryValkyrie")
    expect(glory_drawer).to_contain_text("Metal Taper")
    expect(glory_drawer).not_to_contain_text("Ratchet")
    expect(glory_drawer.locator(".meta-part-chip .part-sprite svg")).to_have_count(2)

    # Expand Blast: CX modular build only; incomplete CX build omitted from top_combos
    cards.nth(0).locator(".meta-row-btn").click()
    blast_drawer = cards.nth(0).locator(".meta-drawer")
    expect(blast_drawer).to_contain_text("TOP COMPLETE REPORTED BUILDS (1)")
    expect(blast_drawer).to_contain_text("CX MODULAR")
    expect(blast_drawer).to_contain_text("Pegasus")
    expect(blast_drawer).to_contain_text("Wheel")
    expect(blast_drawer).to_contain_text("7-60")

    # Change date window to 3 months -> includes WizardRod (also verify all)
    page.get_by_label("Meta date window").select_option("3m")
    expect(page.locator("#meta-date-bounds")).to_have_text(
        "2026-09-11 – 2026-12-10 (anchor 2026-12-10)"
    )
    expect(page.locator("#meta-denominator")).to_have_text("5")
    expect(page.locator("#meta-events-count")).to_have_text("2")
    expect(page.locator(".meta-card")).to_have_count(3)
    expect(page.locator("#meta-list")).to_contain_text("Wizard Rod")
    expect(page.locator("#meta-list")).to_contain_text("Also: Wand Wizard")

    # Sort by 1st-place reports -> Wizard Rod (2) precedes GloryValkyrie (1) precedes Blast (0)
    page.get_by_role("button", name="1st-place reports").click()
    expect(page.get_by_role("button", name="1st-place reports")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator(".meta-card").nth(0)).to_contain_text("Wizard Rod")
    expect(page.locator(".meta-card").nth(1)).to_contain_text("GloryValkyrie")
    expect(page.locator(".meta-card").nth(2)).to_contain_text("Blast")

    # Switch to broader dataset -> includes SharkScale non-3on3 event
    page.get_by_label("Meta dataset").select_option("broader")
    expect(page.locator("#meta-dataset-badge")).to_have_text("BROADER X REPORTS")
    expect(page.locator("#meta-denominator")).to_have_text("6")
    expect(page.locator("#meta-events-count")).to_have_text("3")
    expect(page.locator("#meta-list")).to_contain_text("SharkScale")
    assert_no_overflow(page)


def test_meta_loading_empty_and_error_states(page, meta_browser_app):
    # 1. Loading state
    pending = []
    page.route("**/api/meta/blades*", lambda route: pending.append(route))
    page.goto(meta_browser_app + "#meta")
    expect(page.locator("#meta-list")).to_have_attribute("aria-busy", "true")
    expect(page.locator("#meta-status")).to_contain_text("Loading Blade Meta statistics")
    assert len(pending) == 1
    pending.pop().continue_()
    expect(page.locator("#meta-list")).to_have_attribute("aria-busy", "false")
    page.unroute("**/api/meta/blades*")

    # 2. Empty state
    page.route(
        "**/api/meta/blades*",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=(
                '{"dataset":"eligible","dataset_label":"Eligible 3on3 reports","window":"1m",'
                '"anchor_date":null,"window_start":null,"window_end":null,'
                '"denominator_observations":0,"distinct_events":0,'
                '"coverage":{"scope":"All imported Beyblade X events in local database",'
                '"total_events":0,"by_status":{},"by_source":{},"window_events":0,"window_sources":[]},'
                '"denominator_definition":"Percentage of qualifying reported build observations.",'
                '"blades":[]}'
            ),
        ),
    )
    page.get_by_label("Meta date window").select_option("12m")
    expect(page.locator(".meta-empty-card")).to_contain_text("No qualifying Blade observations")
    expect(page.locator("#meta-date-bounds")).to_have_text("No qualifying dates")
    page.unroute("**/api/meta/blades*")

    # 3. Error state and retry
    page.route(
        "**/api/meta/blades*",
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body='{"detail":"Database unavailable. Retry later."}',
        ),
    )
    page.get_by_label("Meta date window").select_option("all")
    expect(page.locator("#meta-status .notice.error")).to_contain_text("Database unavailable")
    page.unroute("**/api/meta/blades*")
    page.get_by_role("button", name="Retry Meta").click()
    expect(page.locator(".meta-card")).to_have_count(3)


def test_meta_tabs_support_browser_back_and_forward(page, browser_app):
    page.goto(browser_app + "#builder")
    page.get_by_role("link", name="Blade Meta").click()
    expect(page.locator("#meta-view")).to_be_visible()
    page.get_by_role("link", name="Inventory & Deck Builder").click()
    expect(page.locator("#builder-view")).to_be_visible()
    page.go_back()
    expect(page.locator("#meta-view")).to_be_visible()
    assert page.url.endswith("#meta")
    page.go_forward()
    expect(page.locator("#builder-view")).to_be_visible()
    assert page.url.endswith("#builder")


def test_meta_bookmark_restores_filters_sort_and_open_blade(page, browser_app, inventory_csv):
    page.goto(browser_app)
    import_csv(page, inventory_csv)
    storage = "() => localStorage.getItem('deck-scout-inventory-v1')"
    saved = page.evaluate(storage)
    page.get_by_role("link", name="Blade Meta", exact=True).click()
    page.get_by_label("Meta dataset").select_option("broader")
    page.get_by_label("Meta date window").select_option("12m")
    page.locator("[data-sort=events]").click()
    blade = page.locator(".meta-card").filter(has_text="Test blade 2")
    blade.locator(".meta-row-btn").click()
    bookmark = (
        f"{browser_app}/#meta?dataset=broader&window=12m&sort=events"
        f"&blade_id={blade.get_attribute('data-blade-id')}"
    )
    expect(page).to_have_url(bookmark)
    page.reload()
    expect(page.get_by_label("Meta dataset")).to_have_value("broader")
    expect(page.get_by_label("Meta date window")).to_have_value("12m")
    expect(page.locator("[data-sort=events]")).to_have_attribute("aria-pressed", "true")
    expect(blade.locator(".meta-drawer")).to_be_visible()
    assert page.evaluate(storage) == saved

    page.go_back()
    expect(blade.locator(".meta-drawer")).to_be_hidden()
    page.go_back()
    expect(page.locator("[data-sort=share]")).to_have_attribute("aria-pressed", "true")
    page.go_forward()
    expect(page.locator("[data-sort=events]")).to_have_attribute("aria-pressed", "true")
    page.go_forward()
    expect(page).to_have_url(bookmark)
    expect(blade.locator(".meta-drawer")).to_be_visible()
    page.get_by_role("link", name="Inventory & Deck Builder", exact=True).click()
    expect(page.locator("#inventory-count")).to_have_text("9 parts")
    assert page.evaluate(storage) == saved


def test_meta_filter_failure_clears_old_summary_and_recovers(page, meta_browser_app):
    page.goto(meta_browser_app + "#meta")
    expect(page.locator("#meta-denominator")).to_have_text("3")
    page.route(
        "**/api/meta/blades*",
        lambda route: route.fulfill(
            status=503, content_type="application/json", body='{"detail":"Unavailable"}'
        ),
    )
    page.get_by_label("Meta dataset").select_option("broader")
    expect(page.locator("#meta-status .notice.error")).to_contain_text("Unavailable")
    expect(page.locator("#meta-denominator")).to_have_text("—")
    expect(page.locator("#meta-events-count")).to_have_text("—")
    expect(page.locator("#meta-date-bounds")).to_have_text("Unavailable")
    expect(page.locator("#meta-coverage-label")).to_have_text("Unavailable")
    expect(page.locator("#meta-dataset-badge")).to_have_text("BROADER X REPORTS")
    expect(page.locator("#meta-denominator-note")).to_be_empty()
    page.unroute("**/api/meta/blades*")
    page.get_by_role("button", name="Retry Meta").click()
    expect(page.locator("#meta-denominator")).to_have_text("4")


def test_meta_older_response_cannot_replace_latest_filters(page, meta_browser_app):
    page.goto(meta_browser_app + "#meta")
    expect(page.locator("#meta-denominator")).to_have_text("3")
    pending = []

    def hold_three_months(route):
        pending.append((route, route.fetch()))

    page.route("**/api/meta/blades?window=3m&*", hold_three_months)
    page.get_by_label("Meta date window").select_option("3m")
    expect(page.locator("#meta-list")).to_have_attribute("aria-busy", "true")
    expect(page.locator("#meta-denominator")).to_have_text("—")
    page.get_by_label("Meta date window").select_option("all")
    expect(page.locator("#meta-date-bounds")).to_have_text(
        "2026-10-01 – 2026-12-10 (anchor 2026-12-10)"
    )
    assert len(pending) == 1
    route, response = pending.pop()
    with page.expect_response(lambda response: "window=3m&" in response.url):
        route.fulfill(response=response)
    # Wait for the released response body and rendering work to complete.
    page.wait_for_function(
        "metaState.requestSeq === 3 && metaState.loadedKey === 'eligible|all|share'"
    )
    expect(page.locator("#meta-date-bounds")).to_have_text(
        "2026-10-01 – 2026-12-10 (anchor 2026-12-10)"
    )
    expect(page.locator("#meta-list")).to_have_attribute("aria-busy", "false")


def test_meta_share_bars_preserve_small_percentages(page, meta_browser_app):
    data = page.request.get(meta_browser_app + "/api/meta/blades").json()
    data["blades"][0]["share_pct"] = 0.5
    data["blades"][0]["top_combos"][0]["within_blade_share_pct"] = 25.0
    page.route(
        "**/api/meta/blades*",
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(data)
        ),
    )
    page.goto(meta_browser_app + "#meta")
    card = page.locator(".meta-card").first
    expect(card.locator(".meta-share-text")).to_contain_text("0.5%")
    expect(card.locator(".meta-row-btn .meta-bar-fill")).to_have_attribute("style", "width: 0.5%;")
    card.locator(".meta-row-btn").click()
    expect(card.locator(".meta-combo-summary .meta-bar-fill")).to_have_attribute(
        "style", "width: 25%;"
    )
