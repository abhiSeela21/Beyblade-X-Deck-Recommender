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


def _combo_flags(components: list[dict]) -> dict[str, object]:
    roles = {c["role"] for c in components}
    is_cx = bool(roles & {"lockChip", "overBlade", "assistBlade"})
    is_integrated = any(c["configuration"] in {"integrated", "combined"} for c in components)

    cx_complete_with_ratchet = {
        frozenset({"blade", "lockChip", "assistBlade", "ratchet", "bit"}),
        frozenset({"blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit"}),
    }
    cx_complete_integrated = {
        frozenset({"blade", "lockChip", "assistBlade", "bit"}),
        frozenset({"blade", "lockChip", "overBlade", "assistBlade", "bit"}),
    }
    role_set = frozenset(roles)

    if is_cx:
        if role_set in cx_complete_with_ratchet:
            assembly_status = "cx_modular"
        elif is_integrated and role_set in cx_complete_integrated:
            assembly_status = "integrated"
        else:
            assembly_status = "incomplete"
    elif is_integrated:
        assembly_status = "integrated" if role_set == {"blade", "bit"} else "incomplete"
    elif role_set == {"blade", "ratchet", "bit"}:
        assembly_status = "conventional"
    else:
        assembly_status = "incomplete"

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
                if comp["role"] == "blade" and comp["part_id"] not in parts_by_id:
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
            flags = _combo_flags(comps)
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
