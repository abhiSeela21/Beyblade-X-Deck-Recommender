"""Read-only meta statistics queries over imported Beyblade X tournament reports."""

from collections import Counter, defaultdict
from datetime import UTC, date, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Component, Event, Observation, PartRecord
from app.domain.assemblies import ROLES
from app.repository import observation_eligible

WINDOW_DAYS: dict[str, int | None] = {
    "1m": 30,
    "3m": 90,
    "6m": 180,
    "12m": 365,
    "all": None,
}
VALID_DATASETS = {"eligible", "broader"}
VALID_SORTS = {"share", "events", "first_place_count"}


def _combo_components_map(session: Session) -> dict[int, list[dict]]:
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


def _event_local_date(event: Event) -> date:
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


def _combo_flags(components: list[dict], parts_by_id: dict[int, PartRecord]) -> dict[str, object]:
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


def blade_statistics(
    session: Session,
    *,
    window: str = "1m",
    dataset: str = "eligible",
    sort: str = "share",
    top_combos_limit: int = 5,
) -> dict:
    """Aggregate read-only Blade statistics over imported X build observations.

    Each Observation row is counted as one reported build observation (not necessarily a
    complete registered deck or battle win). Distinct events are deduplicated by Event.id.
    Relative windows anchor to the latest qualifying event date in the selected dataset.
    """
    if window not in WINDOW_DAYS:
        raise ValueError(f"Unsupported window: {window}")
    if dataset not in VALID_DATASETS:
        raise ValueError(f"Unsupported dataset: {dataset}")
    if sort not in VALID_SORTS:
        raise ValueError(f"Unsupported sort: {sort}")
    if top_combos_limit < 1:
        raise ValueError("top_combos_limit must be at least 1.")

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

    anchor_date: date | None = None
    window_start: date | None = None
    window_end: date | None = None
    if qualifying:
        event_dates = {ev.id: _event_local_date(ev) for ev, _ in qualifying}
        dates = list(event_dates.values())
        anchor_date = max(dates)
        window_end = anchor_date
        days = WINDOW_DAYS[window]
        window_start = min(dates) if days is None else anchor_date - timedelta(days=days)
        qualifying = [
            (ev, obs) for ev, obs in qualifying if window_start <= event_dates[ev.id] <= window_end
        ]

    combo_components = _combo_components_map(session) if qualifying else {}
    parts_by_id: dict[int, PartRecord] = {}
    if qualifying:
        for comps in combo_components.values():
            for comp in comps:
                if comp["part_id"] not in parts_by_id:
                    part = session.get(PartRecord, comp["part_id"])
                    if part is not None:
                        parts_by_id[comp["part_id"]] = part

    denominator_observations = len(qualifying)
    total_events: set[int] = set()
    blade_obs: Counter[int] = Counter()
    blade_events: dict[int, set[int]] = defaultdict(set)
    blade_first_place: Counter[int] = Counter()
    blade_placement_known: Counter[int] = Counter()
    blade_combo_obs: dict[int, Counter[int]] = defaultdict(Counter)
    blade_combo_events: dict[int, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
    blade_combo_first_place: dict[int, Counter[int]] = defaultdict(Counter)

    window_sources: set[str] = set()
    for ev, obs in qualifying:
        total_events.add(ev.id)
        window_sources.add(ev.source)
        comps = combo_components.get(obs.combo_id, [])
        blade_comp = next((c for c in comps if c["role"] == "blade"), None)
        if blade_comp is None:
            continue
        bid = blade_comp["part_id"]
        blade_obs[bid] += 1
        blade_events[bid].add(ev.id)
        if obs.placement is not None:
            blade_placement_known[bid] += 1
            if obs.placement == 1:
                blade_first_place[bid] += 1
        blade_combo_obs[bid][obs.combo_id] += 1
        blade_combo_events[bid][obs.combo_id].add(ev.id)
        if obs.placement == 1:
            blade_combo_first_place[bid][obs.combo_id] += 1

    blades = []
    for bid, count in blade_obs.items():
        part = parts_by_id[bid]
        meta = part.metadata_json or {}
        top_combos = []
        for combo_id, c_count in sorted(
            blade_combo_obs[bid].items(),
            key=lambda item: (-item[1], -len(blade_combo_events[bid][item[0]]), item[0]),
        ):
            comps = combo_components.get(combo_id, [])
            flags = _combo_flags(comps, parts_by_id)
            if flags["assembly_status"] == "incomplete":
                continue
            top_combos.append(
                {
                    "combo_id": combo_id,
                    "components": comps,
                    **flags,
                    "observation_count": c_count,
                    "distinct_events": len(blade_combo_events[bid][combo_id]),
                    "within_blade_share_pct": round(c_count / count * 100, 1),
                    "first_place_observations": blade_combo_first_place[bid][combo_id],
                }
            )
            if len(top_combos) >= top_combos_limit:
                break
        blades.append(
            {
                "part_id": bid,
                "name": part.name,
                "normalized_name": part.normalized_name,
                "configuration": part.configuration,
                "system": meta.get("System", ""),
                "aliases": meta.get("Aliases", []),
                "observation_count": count,
                "distinct_events": len(blade_events[bid]),
                "share_pct": (
                    round(count / denominator_observations * 100, 1)
                    if denominator_observations
                    else 0.0
                ),
                "first_place_observations": blade_first_place[bid],
                "placement_known_observations": blade_placement_known[bid],
                "top_combos": top_combos,
            }
        )

    if sort == "events":
        blades.sort(
            key=lambda b: (-b["distinct_events"], -b["observation_count"], b["name"], b["part_id"])
        )
    elif sort == "first_place_count":
        blades.sort(
            key=lambda b: (
                -b["first_place_observations"],
                -b["observation_count"],
                b["name"],
                b["part_id"],
            )
        )
    else:
        blades.sort(
            key=lambda b: (-b["observation_count"], -b["distinct_events"], b["name"], b["part_id"])
        )

    for idx, blade in enumerate(blades, start=1):
        blade["rank"] = idx

    return {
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
        "denominator_observations": denominator_observations,
        "distinct_events": len(total_events),
        "coverage": {
            **coverage,
            "window_events": len(total_events),
            "window_sources": sorted(window_sources),
        },
        "denominator_definition": (
            "Percentage of qualifying reported build observations in the selected "
            "dataset and date window."
        ),
        "blades": blades,
    }
