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

from app.db import Base, Event, Observation, SourcePart
from app.domain.inventory import read_inventory
from app.main import SAMPLE, create_app
from app.repository import import_inventory
from tests.browser.test_layout import assert_contrast, assert_no_overflow, assert_readable
from tests.browser.test_meta_explorer import _add_combo, _add_part
from tests.browser.test_workflows import import_csv

pytestmark = pytest.mark.browser


def _add_wbo_part(
    session,
    kind: str,
    name: str,
    external_id: str,
    *,
    config: str = "conventional",
    meta: dict | None = None,
):
    payload = {"Name": name, **(meta or {})}
    part = _add_part(session, kind, name, config=config, meta=payload)
    session.add(
        SourcePart(
            source="wbo",
            kind=kind,
            external_id=external_id,
            part_id=part.id,
        )
    )
    session.flush()
    return part


@pytest.fixture
def blade_details_app(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'blade_details.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    ids = {}
    with factory.begin() as session:
        import_inventory(session, read_inventory(SAMPLE.read_text()))

        b_rod = _add_wbo_part(
            session,
            "blade",
            "WizardRod",
            "wbo-b-rod",
            meta={
                "System": "UX",
                "Aliases": ["Wand Wizard"],
                "RatchetIntegrated": False,
                "SimpleRatchetsOnly": False,
            },
        )
        b_glory = _add_wbo_part(
            session,
            "blade",
            "GloryValkyrie",
            "wbo-b-glory",
            config="integrated",
            meta={
                "System": "UXE",
                "RatchetIntegrated": True,
                "SimpleRatchetsOnly": False,
            },
        )
        b_blast = _add_wbo_part(
            session,
            "blade",
            "Blast",
            "wbo-b-blast",
            config="modular",
            meta={
                "System": "CX",
                "RatchetIntegrated": False,
                "SimpleRatchetsOnly": False,
            },
        )
        b_clock = _add_wbo_part(
            session,
            "blade",
            "ClockMirage",
            "wbo-b-clock",
            config="unknown",
            meta={
                "System": "UX",
                "RatchetIntegrated": False,
                "SimpleRatchetsOnly": True,
            },
        )
        b_zero = _add_wbo_part(
            session,
            "blade",
            "ZeroBlade",
            "wbo-b-zero",
            meta={
                "System": "BX",
                "Aliases": ["ZB"],
                "RatchetIntegrated": False,
                "SimpleRatchetsOnly": False,
            },
        )
        lc_peg = _add_wbo_part(session, "lockChip", "Pegasus", "wbo-lc-peg", config="modular")
        ab_wheel = _add_wbo_part(session, "assistBlade", "Wheel", "wbo-ab-wheel", config="modular")
        r_160 = _add_wbo_part(session, "ratchet", "1-60", "wbo-r-160", meta={"Simple": False})
        r_760 = _add_wbo_part(session, "ratchet", "7-60", "wbo-r-760", meta={"Simple": False})
        r_755 = _add_wbo_part(
            session, "ratchet", "7-55", "wbo-r-755", config="unknown", meta={"Simple": True}
        )
        bit_h = _add_wbo_part(session, "bit", "Hexa", "wbo-bit-h", meta={"Combined": False})
        bit_mt = _add_wbo_part(
            session, "bit", "Metal Taper", "wbo-bit-mt", meta={"Combined": False}
        )
        bit_r = _add_wbo_part(session, "bit", "Rush", "wbo-bit-r", meta={"Combined": False})
        bit_lo = _add_wbo_part(session, "bit", "Low Orb", "wbo-bit-lo", meta={"Combined": False})

        ids = {
            "rod": b_rod.id,
            "glory": b_glory.id,
            "blast": b_blast.id,
            "clock": b_clock.id,
            "zero": b_zero.id,
        }

        c_rod = _add_combo(
            session, "rod-160-h", [("blade", b_rod), ("ratchet", r_160), ("bit", bit_h)]
        )
        c_glory = _add_combo(session, "glory-mt", [("blade", b_glory), ("bit", bit_mt)])
        c_cx = _add_combo(
            session,
            "peg-blast-wheel-760-r",
            [
                ("blade", b_blast),
                ("lockChip", lc_peg),
                ("assistBlade", ab_wheel),
                ("ratchet", r_760),
                ("bit", bit_r),
            ],
        )
        c_cx_inc = _add_combo(
            session,
            "blast-760-r-incomplete",
            [("blade", b_blast), ("ratchet", r_760), ("bit", bit_r)],
        )
        c_clock = _add_combo(
            session, "clock-755-lo", [("blade", b_clock), ("ratchet", r_755), ("bit", bit_lo)]
        )

        ev1 = Event(
            source="wbo",
            local_id="bd-1",
            wbo_event_id=701,
            title="Blade Details Recent A",
            source_url="https://worldbeyblade.org/t/701",
            occurred_at=datetime(2026, 12, 10, 18, 0, tzinfo=UTC),
            timezone="America/Chicago",
            format_code=10,
            combo_status="available",
            first_battle_type=1,
            finals_battle_type=1,
            configuration_source_url="https://worldbeyblade.org/t/701/post",
            raw={"_deck_scout_stage_verification": "confirmed"},
        )
        ev2 = Event(
            source="wbo",
            local_id="bd-2",
            wbo_event_id=702,
            title="Blade Details Recent B",
            source_url="https://worldbeyblade.org/t/702",
            occurred_at=datetime(2026, 12, 1, 18, 0, tzinfo=UTC),
            timezone="America/Chicago",
            format_code=10,
            combo_status="available",
            first_battle_type=1,
            finals_battle_type=1,
            configuration_source_url="https://worldbeyblade.org/t/702/post",
            raw={"_deck_scout_stage_verification": "confirmed"},
        )
        ev_old = Event(
            source="wbo",
            local_id="bd-old",
            wbo_event_id=703,
            title="Blade Details Earlier",
            source_url="https://worldbeyblade.org/t/703",
            occurred_at=datetime(2026, 9, 10, 18, 0, tzinfo=UTC),
            timezone="America/Chicago",
            format_code=10,
            combo_status="available",
            first_battle_type=1,
            finals_battle_type=1,
            configuration_source_url="https://worldbeyblade.org/t/703/post",
            raw={"_deck_scout_stage_verification": "confirmed"},
        )
        ev_broader = Event(
            source="wbo",
            local_id="bd-broader",
            wbo_event_id=704,
            title="Blade Details Broader Only",
            source_url="https://worldbeyblade.org/t/704",
            occurred_at=datetime(2026, 12, 14, 18, 0, tzinfo=UTC),
            timezone="America/Chicago",
            format_code=10,
            combo_status="available",
            first_battle_type=2,
            finals_battle_type=2,
            configuration_source_url="https://worldbeyblade.org/t/704/post",
            raw={},
        )
        session.add_all([ev1, ev2, ev_old, ev_broader])
        session.flush()

        rows = [
            (ev1, "1", c_rod, 1),
            (ev1, "2", c_glory, 2),
            (ev1, "3", c_cx, 3),
            (ev1, "4", c_cx_inc, None),
            (ev1, "5", c_clock, 4),
            (ev2, "1", c_rod, 1),
            (ev_old, "1", c_rod, 2),
            (ev_broader, "1", c_rod, 1),
        ]
        for ev, sid, combo, placement in rows:
            session.add(
                Observation(
                    event_id=ev.id,
                    source_row_id=sid,
                    combo_id=combo.id,
                    placement=placement,
                    first=True,
                )
            )

    app = create_app(factory)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started
    try:
        yield f"http://127.0.0.1:{port}", ids
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        engine.dispose()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_trend_contrast(blade_details_app, page, scheme):
    url, ids = blade_details_app
    page.emulate_media(color_scheme=scheme)
    page.goto(f"{url}/#blade/{ids['rod']}?sort=events")
    card = page.locator(".blade-trend-card")
    expect(card).to_be_visible()
    assert_readable(card.locator(".blade-trend-note.is-sparse"), card)
    assert_readable(card.locator(".blade-cell-sparse").first, card)
    surface = card.evaluate("el => getComputedStyle(el).backgroundColor")
    chart = card.locator(".blade-sparkline")
    for label in chart.locator("text").all():
        assert_contrast(label.evaluate("el => getComputedStyle(el).fill"), surface)
    line = chart.locator("path[fill='none']")
    expect(line).to_be_visible()
    assert_contrast(line.evaluate("el => getComputedStyle(el).stroke"), surface, minimum=3)
    marker = chart.locator("circle").first
    assert_contrast(marker.evaluate("el => getComputedStyle(el).stroke"), surface, minimum=3)


def test_open_blade_details_from_meta_controls_and_history(blade_details_app, page):
    url, ids = blade_details_app
    requests_seen = []
    page.on(
        "request",
        lambda req: requests_seen.append(req.url) if "/api/meta/blades/" in req.url else None,
    )

    page.goto(url)
    page.get_by_role("link", name="Blade Meta").click()
    page.locator(".sort-pills").get_by_role("button", name="Events").click()
    rod_btn = page.locator(".meta-row-btn").filter(has_text="Wizard Rod")
    expect(rod_btn).to_be_visible()
    rod_btn.click()
    drawer = page.locator(".meta-drawer:not([hidden])")
    details_link = drawer.locator(".meta-details-link")
    expect(details_link).to_have_attribute("href", f"#blade/{ids['rod']}?sort=events")
    details_link.click()

    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?sort=events")
    expect(page.locator("#blade-details-view")).to_be_visible()
    expect(page.locator("#blade-details-title")).to_have_text("Wizard Rod")
    expect(page.locator(".blade-hero-sprite svg")).to_have_attribute("width", "150")
    expect(page.locator(".blade-spec-list")).to_contain_text("Wand Wizard")
    expect(page.locator(".blade-spec-list")).to_contain_text("First observed in imported data")
    expect(page.locator(".blade-spec-list")).to_contain_text("2026-09-10")
    expect(page.locator(".blade-spec-link")).to_have_attribute(
        "href", "https://leagues.worldbeyblade.org/api/parts/x"
    )
    expect(page.locator(".blade-kpi-card")).to_have_count(4)
    expect(page.locator(".blade-kpi-grid")).to_contain_text("by events")
    assert any("sort=events" in req and "interval=" not in req for req in requests_seen)
    expect(page.locator(".blade-sparkline")).to_be_visible()
    # Only the 2 periods with reports plot circles; the 3 no_reports weeks render as gaps.
    expect(page.locator(".blade-sparkline circle")).to_have_count(2)
    expect(page.locator(".blade-sparse-badge")).to_have_text("LIMITED COVERAGE")
    # 1m window (2026-11-10 to 2026-12-10) spans 5 calendar weeks: 3 gaps + 2 sparse.
    expect(page.locator(".blade-trend-table tbody tr")).to_have_count(5)
    expect(page.locator(".blade-trend-table")).to_contain_text("No reports")
    expect(page.locator(".blade-trend-table")).to_contain_text("Sparse")
    expect(page.locator(".blade-trend-table")).to_contain_text("1 / 5")
    expect(page.locator("#blade-details-body .combo-result-card")).to_have_count(1)
    expect(page.locator("#blade-details-body .meta-combo-stats")).to_contain_text("100% of blade")

    # Switching weekly -> monthly happens client-side with zero extra API calls.
    count_before_toggle = len(requests_seen)
    page.get_by_role("button", name="Monthly").click()
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?sort=events&interval=monthly")
    expect(page.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
    expect(page.locator(".blade-trend-table tbody tr")).to_have_count(2)
    assert len(requests_seen) == count_before_toggle

    # Expand window to all (Sep..Dec -> 4 monthly periods).
    page.locator("#blade-window").select_option("all")
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?window=all&sort=events&interval=monthly")
    expect(page.locator(".blade-trend-table tbody tr")).to_have_count(4)
    expect(page.locator("#blade-details-body")).to_contain_text("2026-09-10")

    # Switch to broader dataset -> anchor shifts to broader event date.
    page.locator("#blade-dataset").select_option("broader")
    expect(page).to_have_url(
        f"{url}/#blade/{ids['rod']}?dataset=broader&window=all&sort=events&interval=monthly"
    )
    expect(page.locator("#blade-dataset-badge")).to_have_text("BROADER X REPORTS")
    expect(page.locator("#blade-date-bounds")).to_contain_text("anchor 2026-12-14")

    # Browser Back steps through dataset -> window -> interval -> Blade Meta.
    page.go_back()
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?window=all&sort=events&interval=monthly")
    expect(page.locator("#blade-dataset")).to_have_value("eligible")
    expect(page.locator("#blade-date-bounds")).to_contain_text("anchor 2026-12-10")

    page.go_back()
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?sort=events&interval=monthly")
    expect(page.locator("#blade-window")).to_have_value("1m")
    expect(page.locator(".blade-trend-table tbody tr")).to_have_count(2)

    count_before_interval_back = len(requests_seen)
    page.go_back()
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?sort=events")
    expect(page.locator("[data-blade-interval='auto']")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".blade-trend-card h3")).to_contain_text("(weekly)")
    assert len(requests_seen) == count_before_interval_back

    page.go_back()
    expect(page).to_have_url(f"{url}/#meta?sort=events&blade_id={ids['rod']}")
    expect(page.locator("#meta-view")).to_be_visible()
    page.go_forward()
    expect(page).to_have_url(f"{url}/#blade/{ids['rod']}?sort=events")
    expect(page.locator("#blade-details-view")).to_be_visible()


def test_blade_details_integrated_cx_simple_zero_and_combo_handoff(blade_details_app, page):
    url, ids = blade_details_app

    # Integrated blade: no ratchet chip fabricated.
    page.goto(f"{url}/#blade/{ids['glory']}")
    expect(page.locator("#blade-details-title")).to_have_text("GloryValkyrie")
    expect(page.locator(".blade-spec-list")).to_contain_text("Yes")
    chips = page.locator("#blade-details-body .meta-part-chip")
    expect(chips).to_have_count(2)
    expect(page.locator("#blade-details-body .meta-combo-badge").last).to_have_text("INTEGRATED")

    # CX blade: modular roles preserved and incomplete build excluded & noted.
    page.goto(f"{url}/#blade/{ids['blast']}")
    expect(page.locator("#blade-details-title")).to_have_text("Blast")
    expect(page.locator(".blade-builds-header")).to_contain_text(
        "excluded incomplete for this blade: 1"
    )
    expect(page.locator("#blade-details-body .meta-part-chip")).to_have_count(5)
    expect(page.locator(".blade-builds-header")).to_contain_text("Blade window denominator: 2 obs")

    # Simple-only blade: Simple ratchet component explicitly labeled.
    page.goto(f"{url}/#blade/{ids['clock']}")
    expect(page.locator("#blade-details-title")).to_have_text("ClockMirage")
    expect(page.locator(".blade-spec-badges")).to_contain_text("SIMPLE ONLY")
    expect(
        page.locator("#blade-details-body .meta-part-chip").filter(has_text="7-55")
    ).to_contain_text("simple")

    # Zero-report known blade stays honest.
    page.goto(f"{url}/#blade/{ids['zero']}")
    expect(page.locator("#blade-details-title")).to_have_text("ZeroBlade")
    expect(page.locator(".blade-spec-list")).to_contain_text("ZB")
    expect(page.locator(".blade-kpi-grid")).to_contain_text("Unranked")
    expect(page.locator(".blade-spec-list")).to_contain_text("None in Eligible 3on3 reports")
    expect(page.locator("#blade-details-body")).to_contain_text(
        "No complete reported builds in this window."
    )

    # Handoff to Combo Finder keeps the selected Blade.
    page.get_by_role("link", name="Open ZeroBlade in Combo Finder").click()
    expect(page).to_have_url(f"{url}/#combos?part_id={ids['zero']}")
    expect(page.locator("#combo-selected-label")).to_contain_text("ZeroBlade")


def test_blade_details_errors_retry_stale_guard_mobile_and_inventory(blade_details_app, page):
    url, ids = blade_details_app
    page.goto(url)
    import_csv(page, "Item,Type,Qty\nWizard Rod,Blade,1\n1-60,Ratchet,1\nHexa,Bit,1\n")
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    saved_before = page.evaluate("localStorage.getItem('deck-scout-inventory-v1')")

    # 404 unknown blade ID returns documented status and safe message.
    with page.expect_response(lambda res: "/api/meta/blades/999999" in res.url) as res_info:
        page.goto(f"{url}/#blade/999999")
    assert res_info.value.status == 404
    expect(page.locator("#blade-details-status .notice.error")).to_contain_text(
        "part_id references an unknown part."
    )

    # 503 error + retry recovery.
    fail_once = {"flag": True}

    def maybe_fail(route):
        if fail_once["flag"]:
            fail_once["flag"] = False
            route.fulfill(
                status=503,
                content_type="application/json",
                body=json.dumps({"detail": "Temporary outage"}),
            )
            return
        route.continue_()

    page.route(f"**/api/meta/blades/{ids['rod']}**", maybe_fail)
    page.goto(f"{url}/#blade/{ids['rod']}")
    expect(page.locator("#blade-details-status .notice.error")).to_contain_text("Temporary outage")
    page.get_by_role("button", name="Retry Blade details").click()
    expect(page.locator("#blade-details-title")).to_have_text("Wizard Rod")
    page.unroute(f"**/api/meta/blades/{ids['rod']}**")

    # Stale response guard: slow 'all' response must not overwrite fast '1m' response.
    pending_all = []
    page.route(
        f"**/api/meta/blades/{ids['rod']}?window=all*",
        lambda route: pending_all.append((route, route.fetch())),
    )
    page.locator("#blade-window").select_option("all")
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")
    page.locator("#blade-window").select_option("1m")
    expect(page.locator("#blade-date-bounds")).to_contain_text("2026-11-10")
    assert len(pending_all) == 1
    held_route, held_response = pending_all.pop()
    with page.expect_response(lambda res: "window=all" in res.url) as released:
        held_route.fulfill(response=held_response)
    released.value.finished()
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    expect(page.locator("#blade-date-bounds")).to_contain_text("2026-11-10")
    page.unroute(f"**/api/meta/blades/{ids['rod']}?window=all*")

    # Mobile 375px layout check.
    page.set_viewport_size({"width": 375, "height": 812})
    assert_no_overflow(page)

    # Inventory unchanged after navigation and reload.
    page.goto(f"{url}/#builder")
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    saved_after = page.evaluate("localStorage.getItem('deck-scout-inventory-v1')")
    assert saved_after == saved_before


def test_blade_details_invalid_id_ignores_delayed_response(blade_details_app, page):
    url, ids = blade_details_app
    page.goto(f"{url}/#blade/{ids['rod']}")
    expect(page.locator("#blade-details-title")).to_have_text("Wizard Rod")
    expect(page.locator("#blade-date-bounds")).to_contain_text("2026-11-10")

    pending = []
    page.route(
        f"**/api/meta/blades/{ids['rod']}?window=all*",
        lambda route: pending.append((route, route.fetch())),
    )
    page.locator("#blade-window").select_option("all")
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")

    # Navigating to #blade/0 clears prior blade metadata and invalidates the pending request.
    page.goto(f"{url}/#blade/0")
    expect(page.locator("#blade-details-status .notice.error")).to_have_text("Invalid Blade ID.")
    expect(page.locator("#blade-details-title")).to_have_text("Blade Details")
    expect(page.locator("#blade-date-bounds")).to_have_text("Unavailable")
    expect(page.locator("#blade-coverage-label")).to_have_text("")
    expect(page.locator("#blade-details-body")).to_be_empty()
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "false")
    assert len(pending) == 1

    # Releasing the stale 200 response must not replace the invalid-ID state.
    held_route, held_response = pending.pop()
    with page.expect_response(
        lambda res: f"/api/meta/blades/{ids['rod']}" in res.url and "window=all" in res.url
    ) as released:
        held_route.fulfill(response=held_response)
    released.value.finished()
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    expect(page.locator("#blade-details-status .notice.error")).to_have_text("Invalid Blade ID.")
    expect(page.locator("#blade-details-title")).to_have_text("Blade Details")
    expect(page.locator("#blade-date-bounds")).to_have_text("Unavailable")
    expect(page.locator("#blade-coverage-label")).to_have_text("")
    expect(page.locator("#blade-details-body")).to_be_empty()
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "false")
    page.unroute(f"**/api/meta/blades/{ids['rod']}?window=all*")


def test_blade_details_dataset_badge_matches_pending_and_failed_request(blade_details_app, page):
    url, ids = blade_details_app
    page.goto(f"{url}/#blade/{ids['rod']}")
    expect(page.locator("#blade-details-title")).to_have_text("Wizard Rod")
    expect(page.locator("#blade-dataset-badge")).to_have_text("ELIGIBLE 3ON3")

    pending = []
    page.route(
        f"**/api/meta/blades/{ids['rod']}?*dataset=broader*",
        lambda route: pending.append(route),
    )
    page.locator("#blade-dataset").select_option("broader")
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")
    expect(page.locator("#blade-details-status")).to_contain_text("Loading Blade Details")
    expect(page.locator("#blade-dataset-badge")).to_have_text("BROADER X REPORTS")
    assert len(pending) == 1

    # Even after a forced failure, the badge still reflects the selected Broader filter.
    with page.expect_response(
        lambda res: f"/api/meta/blades/{ids['rod']}" in res.url and "dataset=broader" in res.url
    ) as released:
        pending.pop().fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"detail": "Broader temporarily unavailable"}),
        )
    released.value.finished()
    expect(page.locator("#blade-details-status .notice.error")).to_contain_text(
        "Broader temporarily unavailable"
    )
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "false")
    expect(page.locator("#blade-dataset-badge")).to_have_text("BROADER X REPORTS")
    page.unroute(f"**/api/meta/blades/{ids['rod']}?*dataset=broader*")


def test_blade_details_inspect_keyboard_focus_roles_and_inventory(blade_details_app, page):
    url, ids = blade_details_app
    blast_build = page.request.get(f"{url}/api/meta/blades/{ids['blast']}").json()[
        "build_breakdown"
    ]["builds"][0]
    expected_roles = [c["role"] for c in blast_build["components"]]
    expected_part_ids = [str(c["part_id"]) for c in blast_build["components"]]

    page.goto(url)
    import_csv(page, "Item,Type,Qty\nWizard Rod,Blade,2\n1-60,Ratchet,1\n")
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    saved_before = page.evaluate("localStorage.getItem('deck-scout-inventory-v1')")
    page.locator("#part-search").fill("Wizard")
    page.locator("#owned-only").check()

    # Single-Blade inspection from specs card activated with Enter.
    page.goto(f"{url}/#blade/{ids['rod']}")
    spec_inspect = page.locator(".blade-specs-info .inspect-build-button")
    expect(spec_inspect).to_be_visible()
    spec_inspect.focus()
    spec_inspect.press("Enter")

    expect(page.locator("#build-inspection")).to_be_visible()
    expect(page.locator("#inspection-title")).to_be_focused()
    expect(page.locator("#inspection-title")).to_have_text("Wizard Rod")
    expect(page.locator("#inspection-summary")).to_have_text("1 of 1 components owned")
    single_row = page.locator(".inspection-part")
    expect(single_row).to_have_count(1)
    expect(single_row).to_have_attribute("data-role", "blade")
    expect(single_row).to_have_attribute("data-part-id", str(ids["rod"]))
    expect(single_row.locator(".inspection-status")).to_have_text("Owned · 2")

    # Dismissing preserves ordinary inventory filters and saved quantities.
    page.get_by_role("button", name="Back to full inventory").click()
    expect(page.locator("#inventory-editing")).to_be_visible()
    expect(page.locator("#part-search")).to_have_value("Wizard")
    expect(page.locator("#owned-only")).to_be_checked()
    assert page.evaluate("localStorage.getItem('deck-scout-inventory-v1')") == saved_before

    # Complete CX build inspection activated with Enter preserves all roles and IDs.
    page.goto(f"{url}/#blade/{ids['blast']}")
    build_inspect = page.locator(".combo-result-card .inspect-build-button")
    expect(build_inspect).to_be_visible()
    build_inspect.focus()
    build_inspect.press("Enter")

    expect(page.locator("#build-inspection")).to_be_visible()
    expect(page.locator("#inspection-title")).to_be_focused()
    expect(page.locator("#inspection-summary")).to_have_text("0 of 5 components owned")
    rows = page.locator(".inspection-part")
    expect(rows).to_have_count(5)
    assert rows.evaluate_all("els => els.map(el => el.dataset.role)") == expected_roles
    assert rows.evaluate_all("els => els.map(el => el.dataset.partId)") == expected_part_ids
    expect(rows.locator(".inspection-status")).to_have_text(["Missing"] * 5)

    # Dismiss and reload leave saved inventory byte-for-byte identical.
    page.get_by_role("button", name="Back to full inventory").click()
    page.reload()
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    assert page.evaluate("localStorage.getItem('deck-scout-inventory-v1')") == saved_before


def test_blade_details_inspect_catalog_failure_and_retry(blade_details_app, page):
    url, ids = blade_details_app
    page.goto(url)
    import_csv(page, "Item,Type,Qty\nWizard Rod,Blade,1\n1-60,Ratchet,1\n")
    expect(page.locator("#inventory-count")).to_have_text("2 parts")
    saved_before = page.evaluate("localStorage.getItem('deck-scout-inventory-v1')")

    pending_parts = []
    page.route("**/parts", lambda route: pending_parts.append(route))
    page.goto(f"{url}/?fresh=1#blade/{ids['rod']}")
    build_inspect = page.locator(".combo-result-card .inspect-build-button")
    expect(build_inspect).to_be_visible()
    build_inspect.focus()
    build_inspect.press("Enter")

    expect(page.locator("#build-inspection")).to_be_visible()
    expect(page.locator("#inspection-title")).to_be_focused()
    expect(page.locator("#inspection-summary")).to_have_text("Loading inventory…")
    expect(page.locator(".inspection-part .inspection-status")).to_have_text(["Loading…"] * 3)
    assert len(pending_parts) == 1

    # Returning 503 replaces loading state with "Inventory unavailable" and keeps retry usable.
    with page.expect_response(lambda res: res.url.endswith("/parts")) as failed:
        pending_parts.pop().fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps({"detail": "Catalog offline"}),
        )
    failed.value.finished()
    expect(page.locator("#inspection-summary")).to_have_text("Inventory unavailable")
    expect(page.locator(".inspection-part .inspection-status")).to_have_text(["Unavailable"] * 3)
    expect(page.locator("#connection-status")).to_be_visible()
    expect(page.locator("#connection-message")).to_contain_text("Catalog offline")
    retry_btn = page.get_by_role("button", name="Retry connection")
    expect(retry_btn).to_be_enabled()

    # Successful retry updates the same inspection with correct Owned and Missing labels.
    page.unroute("**/parts")
    retry_btn.click()
    expect(page.locator("#connection-status")).to_be_hidden()
    expect(page.locator("#inspection-summary")).to_have_text("2 of 3 components owned")
    rows = page.locator(".inspection-part")
    expect(rows.filter(has_text="Wizard Rod").locator(".inspection-status")).to_have_text(
        "Owned · 1"
    )
    expect(rows.filter(has_text="1-60").locator(".inspection-status")).to_have_text("Owned · 1")
    expect(rows.filter(has_text="Hexa").locator(".inspection-status")).to_have_text("Missing")
    assert page.evaluate("localStorage.getItem('deck-scout-inventory-v1')") == saved_before


def test_blade_details_bookmark_fresh_page_reload_and_history(blade_details_app, page):
    url, ids = blade_details_app
    storage = "() => localStorage.getItem('deck-scout-inventory-v1')"
    page.goto(url)
    import_csv(page, "Item,Type,Qty\nWizard Rod,Blade,1\n1-60,Ratchet,1\nHexa,Bit,1\n")
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    saved_before = page.evaluate(storage)

    # Open a copied non-default Blade Details URL in a fresh page sharing browser storage.
    bookmark = f"{url}/#blade/{ids['rod']}?dataset=broader&window=all&sort=events&interval=monthly"
    fresh = page.context.new_page()
    try:
        requests_seen = []
        fresh.on(
            "request",
            lambda req: requests_seen.append(req.url) if "/api/meta/blades/" in req.url else None,
        )

        fresh.goto(bookmark)
        expect(fresh).to_have_url(bookmark)
        expect(fresh.locator("#blade-details-title")).to_have_text("Wizard Rod")
        expect(fresh.locator("#blade-dataset")).to_have_value("broader")
        expect(fresh.locator("#blade-window")).to_have_value("all")
        expect(fresh.locator("#blade-dataset-badge")).to_have_text("BROADER X REPORTS")
        expect(fresh.locator("#blade-date-bounds")).to_contain_text("anchor 2026-12-14")
        expect(fresh.locator("[data-blade-interval='monthly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by events")
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
        expect(fresh.locator(".blade-trend-table tbody tr")).to_have_count(4)
        assert requests_seen
        assert all("interval=" not in req for req in requests_seen)
        assert any(
            "dataset=broader" in req and "window=all" in req and "sort=events" in req
            for req in requests_seen
        )

        # Reload preserves the exact Blade, controls, rank sort, and trend interval.
        fresh.reload()
        expect(fresh).to_have_url(bookmark)
        expect(fresh.locator("#blade-details-title")).to_have_text("Wizard Rod")
        expect(fresh.locator("#blade-dataset")).to_have_value("broader")
        expect(fresh.locator("#blade-window")).to_have_value("all")
        expect(fresh.locator("[data-blade-interval='monthly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by events")
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
        assert all("interval=" not in req for req in requests_seen)

        # Interval-only pill changes update the URL without issuing new API requests.
        count_before = len(requests_seen)
        fresh.get_by_role("button", name="Weekly").click()
        weekly_bookmark = (
            f"{url}/#blade/{ids['rod']}?dataset=broader&window=all&sort=events&interval=weekly"
        )
        expect(fresh).to_have_url(weekly_bookmark)
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(weekly)")
        fresh.get_by_role("button", name="Auto").click()
        auto_bookmark = f"{url}/#blade/{ids['rod']}?dataset=broader&window=all&sort=events"
        expect(fresh).to_have_url(auto_bookmark)
        expect(fresh.locator("[data-blade-interval='auto']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
        assert len(requests_seen) == count_before

        # History Back/Forward across interval-only steps issues no new API requests.
        fresh.go_back()
        expect(fresh).to_have_url(weekly_bookmark)
        expect(fresh.locator("[data-blade-interval='weekly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(weekly)")
        fresh.go_back()
        expect(fresh).to_have_url(bookmark)
        expect(fresh.locator("[data-blade-interval='monthly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
        assert len(requests_seen) == count_before

        # Navigate to a second Blade with distinct sort & interval, then a plain default Blade URL.
        glory_url = f"{url}/#blade/{ids['glory']}?sort=first_place_count&interval=weekly"
        fresh.goto(glory_url)
        expect(fresh.locator("#blade-details-title")).to_have_text("GloryValkyrie")
        expect(fresh.locator("#blade-dataset")).to_have_value("eligible")
        expect(fresh.locator("#blade-window")).to_have_value("1m")
        expect(fresh.locator("[data-blade-interval='weekly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by 1st-place reports")
        expect(fresh.locator(".blade-trend-card h3")).to_contain_text("(weekly)")

        plain_blast_url = f"{url}/#blade/{ids['blast']}"
        fresh.goto(plain_blast_url)
        expect(fresh.locator("#blade-details-title")).to_have_text("Blast")
        expect(fresh.locator("#blade-dataset")).to_have_value("eligible")
        expect(fresh.locator("#blade-window")).to_have_value("1m")
        expect(fresh.locator("[data-blade-interval='auto']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by share")

        # Back/Forward across distinct Blades and settings restores each state accurately.
        fresh.go_back()
        expect(fresh).to_have_url(glory_url)
        expect(fresh.locator("#blade-details-title")).to_have_text("GloryValkyrie")
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by 1st-place reports")
        expect(fresh.locator("[data-blade-interval='weekly']")).to_have_attribute(
            "aria-pressed", "true"
        )

        fresh.go_back()
        expect(fresh).to_have_url(bookmark)
        expect(fresh.locator("#blade-details-title")).to_have_text("Wizard Rod")
        expect(fresh.locator("#blade-dataset")).to_have_value("broader")
        expect(fresh.locator("#blade-window")).to_have_value("all")
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by events")
        expect(fresh.locator("[data-blade-interval='monthly']")).to_have_attribute(
            "aria-pressed", "true"
        )

        fresh.go_forward()
        expect(fresh).to_have_url(glory_url)
        expect(fresh.locator("#blade-details-title")).to_have_text("GloryValkyrie")
        fresh.go_forward()
        expect(fresh).to_have_url(plain_blast_url)
        expect(fresh.locator("#blade-details-title")).to_have_text("Blast")

        # Invalid query parameters safely fall back to defaults.
        fresh.goto(
            f"{url}/#blade/{ids['rod']}?dataset=invalid&window=99y&sort=bogus&interval=daily"
        )
        expect(fresh.locator("#blade-details-title")).to_have_text("Wizard Rod")
        expect(fresh.locator("#blade-dataset")).to_have_value("eligible")
        expect(fresh.locator("#blade-window")).to_have_value("1m")
        expect(fresh.locator("[data-blade-interval='auto']")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(fresh.locator(".blade-kpi-grid")).to_contain_text("by share")

        # Invalid Blade ID with query params stays safe and does not push #blade/null.
        fresh.goto(f"{url}/#blade/0?dataset=broader&window=all&sort=events&interval=monthly")
        expect(fresh.locator("#blade-details-status .notice.error")).to_have_text(
            "Invalid Blade ID."
        )
        expect(fresh.locator("#blade-dataset")).to_have_value("broader")
        expect(fresh.locator("#blade-window")).to_have_value("all")
        expect(fresh.locator("[data-blade-interval='monthly']")).to_have_attribute(
            "aria-pressed", "true"
        )
        fresh.locator("#blade-window").select_option("3m")
        expect(fresh).to_have_url(
            f"{url}/#blade/0?dataset=broader&window=all&sort=events&interval=monthly"
        )
        expect(fresh.locator("#blade-details-status .notice.error")).to_have_text(
            "Invalid Blade ID."
        )

        # Saved inventory remains byte-for-byte identical.
        assert all("interval=" not in req for req in requests_seen)
        assert fresh.evaluate(storage) == saved_before
    finally:
        fresh.close()


def test_blade_details_reuses_inflight_request_across_interval_history(blade_details_app, page):
    url, ids = blade_details_app
    storage = "() => localStorage.getItem('deck-scout-inventory-v1')"
    page.goto(url)
    import_csv(page, "Item,Type,Qty\nWizard Rod,Blade,1\n1-60,Ratchet,1\nHexa,Bit,1\n")
    expect(page.locator("#inventory-count")).to_have_text("3 parts")
    saved_before = page.evaluate(storage)

    pending = []
    requests_seen = []

    def hold_blade(route):
        requests_seen.append(route.request.url)
        pending.append(route)

    page.route(f"**/api/meta/blades/{ids['rod']}*", hold_blade)
    weekly_url = f"{url}/#blade/{ids['rod']}?interval=weekly"
    monthly_url = f"{url}/#blade/{ids['rod']}?interval=monthly"

    page.goto(weekly_url)
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")
    expect(page.locator("[data-blade-interval='weekly']")).to_have_attribute("aria-pressed", "true")
    assert len(requests_seen) == 1
    assert len(pending) == 1

    # Switching interval and stepping Back/Forward while loading reuses the held request.
    page.get_by_role("button", name="Monthly").click()
    expect(page).to_have_url(monthly_url)
    expect(page.locator("[data-blade-interval='monthly']")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")

    page.go_back()
    expect(page).to_have_url(weekly_url)
    expect(page.locator("[data-blade-interval='weekly']")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")

    page.go_forward()
    expect(page).to_have_url(monthly_url)
    expect(page.locator("[data-blade-interval='monthly']")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "true")

    # Wait for two animation frames to prove no extra async request was queued before release.
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    assert len(requests_seen) == 1
    assert len(pending) == 1
    assert "interval=" not in requests_seen[0]

    # Releasing the single held response renders Wizard Rod using the final Monthly interval.
    held_route = pending.pop()
    with page.expect_response(lambda res: f"/api/meta/blades/{ids['rod']}" in res.url) as released:
        held_route.continue_()
    assert released.value.status == 200
    released.value.finished()

    expect(page.locator("#blade-details-title")).to_have_text("Wizard Rod")
    expect(page.locator("#blade-details-body")).to_have_attribute("aria-busy", "false")
    expect(page.locator("[data-blade-interval='monthly']")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator(".blade-trend-card h3")).to_contain_text("(monthly)")
    expect(page.locator(".blade-trend-table tbody tr")).to_have_count(2)
    assert len(requests_seen) == 1
    assert "interval=" not in requests_seen[0]
    assert page.evaluate(storage) == saved_before
    page.unroute(f"**/api/meta/blades/{ids['rod']}*")
