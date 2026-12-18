from datetime import UTC, datetime

import pytest

from app.db import ComboRecord, Component, Event, Observation, PartRecord
from app.meta_repository import blade_statistics


def _add_part(
    session, kind: str, name: str, *, config: str = "conventional", meta: dict | None = None
):
    part = PartRecord(
        kind=kind,
        name=name,
        normalized_name=name.lower().replace(" ", "").replace("-", ""),
        configuration=config,
        metadata_json=meta or {},
    )
    session.add(part)
    session.flush()
    return part


def _add_combo(session, key: str, role_parts: list[tuple[str, PartRecord]]) -> ComboRecord:
    combo = ComboRecord(composition_key=key)
    session.add(combo)
    session.flush()
    for role, part in role_parts:
        session.add(Component(combo_id=combo.id, role=role, part_id=part.id))
    session.flush()
    return combo


def test_blade_statistics_empty_database(factory):
    with factory() as session:
        res = blade_statistics(session)
    assert res["dataset"] == "eligible"
    assert res["window"] == "1m"
    assert res["anchor_date"] is None
    assert res["denominator_observations"] == 0
    assert res["distinct_events"] == 0
    assert res["blades"] == []
    assert res["coverage"] == {
        "scope": "All imported Beyblade X events (format_code=10) in local database",
        "total_events": 0,
        "by_status": {},
        "by_source": {},
        "window_events": 0,
        "window_sources": [],
    }


def test_blade_statistics_counts_observations_distinct_events_and_eligibility(factory):
    with factory() as session:
        b_rod = _add_part(
            session, "blade", "WizardRod", meta={"System": "UX", "Aliases": ["Wand Wizard"]}
        )
        b_shark = _add_part(session, "blade", "SharkScale", meta={"System": "UX"})
        r_160 = _add_part(session, "ratchet", "1-60")
        r_360 = _add_part(session, "ratchet", "3-60")
        bit_h = _add_part(session, "bit", "Hexa")
        bit_r = _add_part(session, "bit", "Rush")

        c_rod = _add_combo(
            session, "rod-160-h", [("blade", b_rod), ("ratchet", r_160), ("bit", bit_h)]
        )
        c_shark = _add_combo(
            session, "shark-360-r", [("blade", b_shark), ("ratchet", r_360), ("bit", bit_r)]
        )

        # Event 1: eligible 3on3 (2 observations of WizardRod in same event -> 2 obs, 1 event)
        ev1 = Event(
            source="wbo",
            local_id="e1",
            title="Eligible Event",
            occurred_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/1",
            first_battle_type=1,
            finals_battle_type=1,
            configuration_source_url="https://example.com/1/post",
            combo_status="available",
        )
        # Event 2: non-3on3 (first_battle_type=2), available but NOT eligible
        ev2 = Event(
            source="wbo",
            local_id="e2",
            title="Counter Event",
            occurred_at=datetime(2026, 12, 11, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/2",
            first_battle_type=2,
            finals_battle_type=2,
            configuration_source_url="https://example.com/2/post",
            combo_status="available",
        )
        # Event 3: pending newer event — must NOT move anchor_date
        ev3 = Event(
            source="wbo",
            local_id="e3",
            title="Pending Future Event",
            occurred_at=datetime(2026, 12, 16, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/3",
            first_battle_type=1,
            finals_battle_type=1,
            configuration_source_url="https://example.com/3/post",
            combo_status="pending",
        )
        session.add_all([ev1, ev2, ev3])
        session.flush()

        session.add_all(
            [
                Observation(
                    event_id=ev1.id,
                    source_row_id="1",
                    combo_id=c_rod.id,
                    placement=1,
                    first=True,
                    finals=True,
                ),
                Observation(
                    event_id=ev1.id,
                    source_row_id="2",
                    combo_id=c_rod.id,
                    placement=None,
                    first=True,
                    finals=False,
                ),
                Observation(
                    event_id=ev1.id,
                    source_row_id="3",
                    combo_id=c_shark.id,
                    placement=2,
                    first=True,
                    finals=True,
                ),
                Observation(
                    event_id=ev2.id,
                    source_row_id="1",
                    combo_id=c_shark.id,
                    placement=1,
                    first=True,
                    finals=True,
                ),
            ]
        )
        session.commit()

        elig = blade_statistics(session, dataset="eligible", window="1m")
        assert elig["anchor_date"] == "2026-12-10"
        assert elig["denominator_observations"] == 3
        assert elig["distinct_events"] == 1
        assert elig["coverage"] == {
            "scope": "All imported Beyblade X events (format_code=10) in local database",
            "total_events": 3,
            "by_status": {"available": 2, "pending": 1},
            "by_source": {"wbo": {"available": 2, "pending": 1}},
            "window_events": 1,
            "window_sources": ["wbo"],
        }

        rod_row, shark_row = elig["blades"]
        assert rod_row["name"] == "WizardRod"
        assert rod_row["aliases"] == ["Wand Wizard"]
        assert rod_row["observation_count"] == 2
        assert rod_row["distinct_events"] == 1
        assert rod_row["share_pct"] == 66.7
        assert rod_row["first_place_observations"] == 1
        assert rod_row["placement_known_observations"] == 1
        assert shark_row["observation_count"] == 1
        assert shark_row["share_pct"] == 33.3

        broader = blade_statistics(session, dataset="broader", window="1m")
        assert broader["anchor_date"] == "2026-12-11"
        assert broader["denominator_observations"] == 4
        assert broader["distinct_events"] == 2


def test_blade_statistics_date_windows_and_integrated_cx_assemblies(factory):
    with factory() as session:
        b_glory = _add_part(
            session, "blade", "GloryValkyrie", config="integrated", meta={"System": "UXE"}
        )
        b_blast = _add_part(session, "blade", "Blast", config="modular", meta={"System": "CX"})
        lc_peg = _add_part(session, "lockChip", "Pegasus", config="modular")
        ab_wheel = _add_part(session, "assistBlade", "Wheel", config="modular")
        r_760 = _add_part(session, "ratchet", "7-60")
        bit_mt = _add_part(session, "bit", "Metal Taper")
        bit_r = _add_part(session, "bit", "Rush")

        # Integrated blade: no ratchet component
        c_glory = _add_combo(session, "glory-mt", [("blade", b_glory), ("bit", bit_mt)])
        # CX modular blade: lockChip + blade + assistBlade + ratchet + bit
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

        ev_old = Event(
            source="wbo",
            local_id="old",
            title="Old Event",
            occurred_at=datetime(2026, 10, 1, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/old",
            first_battle_type=1,
            configuration_source_url="https://example.com/old/post",
            combo_status="available",
        )
        ev_new = Event(
            source="wbo",
            local_id="new",
            title="New Event",
            occurred_at=datetime(2026, 12, 10, 12, 0, tzinfo=UTC),
            format_code=10,
            source_url="https://example.com/new",
            first_battle_type=1,
            configuration_source_url="https://example.com/new/post",
            combo_status="available",
        )
        session.add_all([ev_old, ev_new])
        session.flush()
        session.add_all(
            [
                Observation(
                    event_id=ev_old.id, source_row_id="1", combo_id=c_cx.id, placement=1, first=True
                ),
                Observation(
                    event_id=ev_new.id,
                    source_row_id="1",
                    combo_id=c_glory.id,
                    placement=1,
                    first=True,
                ),
            ]
        )
        session.commit()

        win_1m = blade_statistics(session, window="1m")
        assert win_1m["denominator_observations"] == 1
        assert [b["name"] for b in win_1m["blades"]] == ["GloryValkyrie"]
        glory_combo = win_1m["blades"][0]["top_combos"][0]
        assert glory_combo["integrated"] is True
        assert glory_combo["cx_modular"] is False
        assert [c["role"] for c in glory_combo["components"]] == ["blade", "bit"]

        win_3m = blade_statistics(session, window="3m", sort="events")
        assert win_3m["denominator_observations"] == 2
        blast_row = next(b for b in win_3m["blades"] if b["name"] == "Blast")
        cx_combo = blast_row["top_combos"][0]
        assert cx_combo["cx_modular"] is True
        assert cx_combo["integrated"] is False
        assert [c["role"] for c in cx_combo["components"]] == [
            "blade",
            "lockChip",
            "assistBlade",
            "ratchet",
            "bit",
        ]


def test_blade_statistics_validates_inputs(factory):
    with factory() as session:
        with pytest.raises(ValueError, match="window"):
            blade_statistics(session, window="99y")
        with pytest.raises(ValueError, match="dataset"):
            blade_statistics(session, dataset="invalid")
        with pytest.raises(ValueError, match="sort"):
            blade_statistics(session, sort="win_rate")


def test_blade_statistics_event_timezone_and_incomplete_non_integrated(factory):
    with factory() as session:
        b_unknown = _add_part(session, "blade", "UnknownBlade", config="unknown")
        b_glory = _add_part(session, "blade", "GloryValkyrie", config="integrated")
        b_blast = _add_part(session, "blade", "Blast", config="modular", meta={"System": "CX"})
        b_rage = _add_part(session, "blade", "Rage", config="modular", meta={"System": "CXE"})
        lc_tiga = _add_part(session, "lockChip", "Tiga", config="modular")
        ab_wheel = _add_part(session, "assistBlade", "Wheel", config="modular")
        r_760 = _add_part(session, "ratchet", "7-60")
        bit_b = _add_part(session, "bit", "Ball", config="conventional")

        # 1. Missing ratchet on non-integrated/unknown build -> incomplete, excluded from top_combos
        c_no_ratchet = _add_combo(
            session, "unknown-no-ratchet", [("blade", b_unknown), ("bit", bit_b)]
        )
        # 2. Integrated blade without bit -> incomplete, excluded from top_combos
        c_glory_no_bit = _add_combo(session, "glory-no-bit", [("blade", b_glory)])
        # 3. CX build without lockChip -> incomplete, excluded from top_combos
        c_cx_no_chip = _add_combo(
            session,
            "blast-wheel-760-b",
            [("blade", b_blast), ("assistBlade", ab_wheel), ("ratchet", r_760), ("bit", bit_b)],
        )
        # 4. CX modular blade + ratchet + bit missing BOTH lockChip and assistBlade -> incomplete
        c_cx_bare = _add_combo(
            session, "blast-760-b", [("blade", b_blast), ("ratchet", r_760), ("bit", bit_b)]
        )
        # 5. CXE modular blade missing overBlade -> incomplete
        c_cxe_no_over = _add_combo(
            session,
            "tiga-rage-wheel-760-b",
            [
                ("lockChip", lc_tiga),
                ("blade", b_rage),
                ("assistBlade", ab_wheel),
                ("ratchet", r_760),
                ("bit", bit_b),
            ],
        )

        # 2026-12-11T04:00:00Z is 2026-12-10 22:00 in America/Chicago (local calendar date: Dec 10)
        ev = Event(
            source="ai-athlete-cup",
            local_id="tz1",
            title="Timezone Event",
            occurred_at=datetime(2026, 12, 11, 4, 0, tzinfo=UTC),
            timezone="America/Chicago",
            format_code=10,
            source_url="https://example.com/tz1",
            first_battle_type=1,
            configuration_source_url="https://example.com/tz1/rules",
            combo_status="available",
        )
        session.add(ev)
        session.flush()
        session.add_all(
            [
                Observation(
                    event_id=ev.id,
                    source_row_id="1",
                    combo_id=c_no_ratchet.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev.id,
                    source_row_id="2",
                    combo_id=c_glory_no_bit.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev.id,
                    source_row_id="3",
                    combo_id=c_cx_no_chip.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev.id,
                    source_row_id="4",
                    combo_id=c_cx_bare.id,
                    placement=1,
                    first=True,
                ),
                Observation(
                    event_id=ev.id,
                    source_row_id="5",
                    combo_id=c_cxe_no_over.id,
                    placement=1,
                    first=True,
                ),
            ]
        )
        session.commit()

        res = blade_statistics(session, window="1m")
        assert res["anchor_date"] == "2026-12-10"
        assert res["coverage"]["by_source"] == {"ai-athlete-cup": {"available": 1}}
        assert res["coverage"]["window_sources"] == ["ai-athlete-cup"]
        assert res["denominator_observations"] == 5
        blast_row = next(b for b in res["blades"] if b["name"] == "Blast")
        assert blast_row["observation_count"] == 2
        assert blast_row["top_combos"] == []
        for blade in res["blades"]:
            assert blade["top_combos"] == []
