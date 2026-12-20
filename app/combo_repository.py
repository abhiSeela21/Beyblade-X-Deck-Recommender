"""Read-only exploration of complete reported assemblies, independent of ranking."""

from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import PartRecord
from app.domain.assemblies import ROLES
from app.explorer_repository import (
    Reports,
    combo_components_map,
    combo_flags,
    load_report_window,
    report_citations,
)
from app.repository import application_parts


def explorer_catalog(session: Session):
    records = {part.id: part for part in session.scalars(select(PartRecord))}
    # Source-backed Simple classifications stay application-only, as in /parts.
    projected = {part.id: part for part in application_parts(session)}
    descriptors = {}
    for part_id, record in records.items():
        part = projected[part_id]
        descriptors[part_id] = {
            "part_id": part_id,
            "role": record.kind,
            "name": record.name,
            "normalized_name": record.normalized_name,
            "configuration": part.configuration,
            "system": part.system,
            "aliases": (record.metadata_json or {}).get("Aliases", []),
        }
    return records, descriptors


def complete_combo_descriptors(components_by_combo: dict, records: dict, descriptors: dict) -> dict:
    complete = {}
    for combo_id, components in components_by_combo.items():
        if any(records[c["part_id"]].kind != c["role"] for c in components):
            continue
        components = [
            {**c, "configuration": descriptors[c["part_id"]]["configuration"]} for c in components
        ]
        flags = combo_flags(components, records)
        if flags["assembly_status"] == "incomplete":
            continue
        complete[combo_id] = {
            "combo_id": combo_id,
            "label": " ".join(c["name"] for c in components),
            "part_ids": [c["part_id"] for c in components],
            "components": components,
            **flags,
        }
    return complete


def explorer_part(descriptors: dict, part_id: int, role: str, field: str) -> dict:
    if part_id not in descriptors:
        raise LookupError(f"{field} references an unknown part.")
    part = descriptors[part_id]
    if part["role"] != role:
        raise ValueError(f"{field} must reference a {role} part.")
    return part


def _summary(report, complete: dict) -> dict:
    metadata = report.metadata
    total = metadata["denominator_observations"]
    supported = sum(obs.combo_id in complete for _, obs in report.observations)
    return {
        **metadata,
        "dataset_observations": total,
        "dataset_distinct_events": metadata["distinct_events"],
        "complete_observations": supported,
        "excluded_incomplete_observations": total - supported,
    }


def combo_statistics(
    session: Session,
    *,
    part_id: int,
    role: str = "blade",
    ratchet_id: int | None = None,
    bit_id: int | None = None,
    window: str = "1m",
    dataset: str = "eligible",
    sort: str = "observations",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    if role not in ROLES:
        raise ValueError(f"Unsupported role: {role}")
    if sort not in {"observations", "events"}:
        raise ValueError(f"Unsupported sort: {sort}")
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Use limit 1–100 and a nonnegative offset.")
    records, descriptors = explorer_catalog(session)
    selected = explorer_part(descriptors, part_id, role, "part_id")
    filters = {role: part_id}
    for field, secondary_id, secondary_role in (
        ("ratchet_id", ratchet_id, "ratchet"),
        ("bit_id", bit_id, "bit"),
    ):
        if secondary_id is not None:
            explorer_part(descriptors, secondary_id, secondary_role, field)
    # Keep both predicates when the primary role is ratchet/bit: conflicting
    # known IDs correctly produce no matches rather than replacing a filter.
    predicates = list(filters.items())
    if ratchet_id is not None:
        predicates.append(("ratchet", ratchet_id))
    if bit_id is not None:
        predicates.append(("bit", bit_id))

    report = load_report_window(session, window=window, dataset=dataset)
    complete = complete_combo_descriptors(combo_components_map(session), records, descriptors)
    matches = {
        cid: combo
        for cid, combo in complete.items()
        if all(
            any(c["role"] == kind and c["part_id"] == pid for c in combo["components"])
            for kind, pid in predicates
        )
    }
    counts: Counter[int] = Counter()
    events: dict[int, set] = defaultdict(set)
    observations: dict[int, Reports] = defaultdict(list)
    first_places: Counter[int] = Counter()
    known_placements: Counter[int] = Counter()
    matching_events = set()
    for event, obs in report.observations:
        if obs.combo_id not in matches:
            continue
        cid = obs.combo_id
        counts[cid] += 1
        events[cid].add(event.id)
        observations[cid].append((event, obs))
        matching_events.add(event.id)
        known_placements[cid] += obs.placement is not None
        first_places[cid] += obs.placement == 1

    denominator = sum(counts.values())
    combos = [
        {
            **matches[cid],
            "observation_count": count,
            "distinct_events": len(events[cid]),
            "share_pct": round(100 * count / denominator, 1),
            "first_place_observations": first_places[cid],
            "placement_known_observations": known_placements[cid],
        }
        for cid, count in counts.items()
    ]

    def order(combo):
        obs, evs = combo["observation_count"], combo["distinct_events"]
        primary = (-evs, -obs) if sort == "events" else (-obs, -evs)
        return (*primary, combo["label"].casefold(), combo["combo_id"])

    combos.sort(key=order)
    for rank, combo in enumerate(combos, 1):
        combo["rank"] = rank
    return {
        **_summary(report, complete),
        "filters": {"part_id": part_id, "role": role, "ratchet_id": ratchet_id, "bit_id": bit_id},
        "part": selected,
        "sort": sort,
        "denominator_observations": denominator,
        "denominator_definition": (
            "Percentage of complete reported build observations matching the primary part "
            "and all secondary filters in the selected dataset/window, before pagination."
        ),
        "distinct_events": len(matching_events),
        "total_combos": len(combos),
        "limit": limit,
        "offset": offset,
        "has_more": offset + limit < len(combos),
        "combos": [
            {**combo, "events": report_citations(observations[combo["combo_id"]])}
            for combo in combos[offset : offset + limit]
        ],
    }


def explorer_parts(session: Session, *, role: str = "blade", dataset: str = "eligible") -> dict:
    """All physical parts in a role, with all-imported complete-report counts."""
    if role not in ROLES:
        raise ValueError(f"Unsupported role: {role}")
    records, descriptors = explorer_catalog(session)
    report = load_report_window(session, window="all", dataset=dataset)
    complete = complete_combo_descriptors(combo_components_map(session), records, descriptors)
    counts: Counter[int] = Counter()
    events: dict[int, set] = defaultdict(set)
    for event, obs in report.observations:
        combo = complete.get(obs.combo_id)
        if combo is None:
            continue
        for component in combo["components"]:
            if component["role"] == role:
                pid = component["part_id"]
                counts[pid] += 1
                events[pid].add(event.id)
    parts = [
        {**part, "observation_count": counts[pid], "distinct_events": len(events[pid])}
        for pid, part in descriptors.items()
        if part["role"] == role
    ]
    parts.sort(
        key=lambda p: (
            -p["observation_count"],
            -p["distinct_events"],
            p["name"].casefold(),
            p["part_id"],
        )
    )
    summary = _summary(report, complete)
    return {
        **summary,
        "role": role,
        "denominator_observations": summary["complete_observations"],
        "denominator_definition": (
            "All complete reported build observations in the selected dataset across all "
            "imported event dates. Part counts count only builds containing this physical role."
        ),
        "parts": parts,
    }
