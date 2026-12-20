"""Shared read-only report scope and assembly descriptors for explorer APIs."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Component, Event, Observation, PartRecord
from app.domain.assemblies import ROLES
from app.repository import event_dict, observation_eligible

WINDOW_DAYS = {"1m": 30, "3m": 90, "6m": 180, "12m": 365, "all": None}
VALID_DATASETS = {"eligible", "broader"}
Reports = list[tuple[Event, Observation]]


@dataclass
class ReportWindow:
    observations: Reports
    metadata: dict
    all_imported_observations: Reports


def combo_components_map(session: Session) -> dict[int, list[dict]]:
    """Return ordered component descriptors per combo_id without fabricating missing roles."""
    role_rank = {role: idx for idx, role in enumerate(ROLES)}
    rows = session.execute(
        select(Component.combo_id, Component.role, PartRecord).join(
            PartRecord, Component.part_id == PartRecord.id
        )
    )
    grouped: dict[int, list[tuple[int, dict]]] = defaultdict(list)
    for combo_id, role, part in rows:
        grouped[combo_id].append(
            (
                role_rank.get(role, len(ROLES)),
                {
                    "role": role,
                    "part_id": part.id,
                    "name": part.name,
                    "configuration": part.configuration,
                },
            )
        )
    return {
        combo_id: [item for _, item in sorted(items, key=lambda pair: pair[0])]
        for combo_id, items in grouped.items()
    }


def event_local_date(event: Event) -> date:
    """Convert event.occurred_at to the event's local calendar date."""
    dt = event.occurred_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    tz_name = (event.timezone or "UTC").strip() or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = UTC
    return dt.astimezone(tz).date()


def observation_provenance(event: Event, row: Observation) -> dict:
    return {
        "source_row_id": row.source_row_id,
        "placement": row.placement,
        "first": row.first,
        "finals": row.finals,
        "eligible_3on3_stage": observation_eligible(event, row),
    }


def report_citations(reports: Reports) -> list[dict]:
    """Group citations by event while retaining each row in the requested scope."""
    events = {}
    for event, row in reports:
        if event.id not in events:
            events[event.id] = {
                **event_dict(event),
                "event_date": event_local_date(event).isoformat(),
                "source": event.source,
                "source_event_id": event.local_id,
                "first_battle_type": event.first_battle_type,
                "finals_battle_type": event.finals_battle_type,
                "observations": [],
            }
        events[event.id]["observations"].append(observation_provenance(event, row))
    return [events[event_id] for event_id in sorted(events)]


def combo_flags(components: list[dict], parts_by_id: dict[int, PartRecord]) -> dict[str, object]:
    by_role = {c["role"]: c for c in components}
    roles = set(by_role)
    blade = by_role.get("blade")
    bit = by_role.get("bit")
    ratchet = by_role.get("ratchet")

    blade_meta = (parts_by_id[blade["part_id"]].metadata_json or {}) if blade else {}
    ratchet_meta = (parts_by_id[ratchet["part_id"]].metadata_json or {}) if ratchet else {}

    blade_config = blade["configuration"] if blade else ""
    bit_config = bit["configuration"] if bit else ""
    ratchet_config = ratchet["configuration"] if ratchet else ""
    system = blade_meta.get("System", "")

    is_cx = (
        blade_config == "modular"
        or system in {"CX", "CXE"}
        or bool(roles & {"lockChip", "overBlade", "assistBlade"})
    )
    integrated_blade = blade_config == "integrated" or blade_meta.get("RatchetIntegrated") is True
    integrated_bit = bit_config == "combined"
    is_integrated = integrated_blade or integrated_bit

    if blade is None or bit is None:
        assembly_status = "incomplete"
    elif blade_config == "unknown" or bit_config == "unknown" or ratchet_config == "unknown":
        assembly_status = "incomplete"
    elif integrated_blade and integrated_bit:
        assembly_status = "incomplete"
    else:
        expected = {"blade", "bit"}
        if blade_config == "modular" or system in {"CX", "CXE"}:
            expected |= {"lockChip", "assistBlade"}
            if system == "CXE":
                expected.add("overBlade")
        if not integrated_blade and not integrated_bit:
            expected.add("ratchet")

        simple_only = blade_config == "simple_only" or blade_meta.get("SimpleRatchetsOnly") is True
        simple_ratchet_ok = not simple_only or (
            not integrated_bit
            and ratchet is not None
            and (ratchet_config == "simple" or ratchet_meta.get("Simple") is True)
        )

        if roles != expected or not simple_ratchet_ok:
            assembly_status = "incomplete"
        elif is_integrated:
            assembly_status = "integrated"
        elif is_cx:
            assembly_status = "cx_modular"
        else:
            assembly_status = "conventional"

    return {
        "integrated": is_integrated,
        "cx_modular": is_cx,
        "assembly_status": assembly_status,
    }


def load_report_window(session: Session, *, window: str, dataset: str) -> ReportWindow:
    if window not in WINDOW_DAYS:
        raise ValueError(f"Unsupported window: {window}")
    if dataset not in VALID_DATASETS:
        raise ValueError(f"Unsupported dataset: {dataset}")

    all_events = list(
        session.scalars(
            select(Event)
            .where(Event.format_code == 10)
            .order_by(Event.occurred_at.desc(), Event.id)
        )
    )
    by_source: dict[str, Counter[str]] = defaultdict(Counter)
    for event in all_events:
        by_source[event.source][event.combo_status] += 1
    coverage = {
        "scope": "All imported Beyblade X events (format_code=10) in local database",
        "total_events": len(all_events),
        "by_status": dict(Counter(event.combo_status for event in all_events)),
        "by_source": {src: dict(counts) for src, counts in sorted(by_source.items())},
    }
    available_events = {
        event.id: event for event in all_events if event.combo_status == "available"
    }

    qualifying: list[tuple[Event, Observation]] = []
    if available_events:
        obs_rows = session.scalars(
            select(Observation)
            .where(Observation.event_id.in_(available_events))
            .order_by(Observation.id)
        )
        for obs in obs_rows:
            ev = available_events[obs.event_id]
            if dataset == "eligible" and not observation_eligible(ev, obs):
                continue
            qualifying.append((ev, obs))

    all_imported_observations = qualifying
    anchor_date: date | None = None
    window_start: date | None = None
    window_end: date | None = None
    if qualifying:
        event_dates = {ev.id: event_local_date(ev) for ev, _ in qualifying}
        dates = list(event_dates.values())
        anchor_date = max(dates)
        window_end = anchor_date
        days = WINDOW_DAYS[window]
        window_start = min(dates) if days is None else anchor_date - timedelta(days=days)
        qualifying = [
            (ev, obs) for ev, obs in qualifying if window_start <= event_dates[ev.id] <= window_end
        ]

    window_events = {ev.id for ev, _ in qualifying}
    return ReportWindow(
        qualifying,
        {
            "dataset": dataset,
            "dataset_label": (
                "Eligible 3on3 reports"
                if dataset == "eligible"
                else "Broader imported X reports (includes non-3on3 or unverified stages)"
            ),
            "window": window,
            "anchor_date": anchor_date.isoformat() if anchor_date else None,
            "window_start": window_start.isoformat() if window_start else None,
            "window_end": window_end.isoformat() if window_end else None,
            "denominator_observations": len(qualifying),
            "distinct_events": len(window_events),
            "coverage": {
                **coverage,
                "window_events": len(window_events),
                "window_sources": sorted({ev.source for ev, _ in qualifying}),
            },
        },
        all_imported_observations,
    )
