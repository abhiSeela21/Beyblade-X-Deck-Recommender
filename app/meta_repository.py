"""Read-only Blade statistics over imported tournament reports."""

from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import PartRecord
from app.explorer_repository import (
    VALID_DATASETS,
    WINDOW_DAYS,
    Reports,
    combo_components_map,
    combo_flags,
    load_report_window,
    report_citations,
)

VALID_SORTS = {"share", "events", "first_place_count"}
REPORT_SHARE_DEFINITION = (
    "Percentage of qualifying reported build observations in the selected dataset and date window."
)


def blade_rank_key(blade: dict, sort: str) -> tuple:
    observation_count = blade["observation_count"]
    if sort == "events":
        counts = (-blade["distinct_events"], -observation_count)
    elif sort == "first_place_count":
        counts = (-blade["first_place_observations"], -observation_count)
    else:
        counts = (-observation_count, -blade["distinct_events"])
    return (*counts, blade["name"], blade["part_id"])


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

    report = load_report_window(session, window=window, dataset=dataset)
    qualifying = report.observations

    combo_components = combo_components_map(session) if qualifying else {}
    parts_by_id = (
        {part.id: part for part in session.scalars(select(PartRecord))} if qualifying else {}
    )

    denominator_observations = len(qualifying)
    blade_obs: Counter[int] = Counter()
    blade_events: dict[int, set[int]] = defaultdict(set)
    blade_first_place: Counter[int] = Counter()
    blade_placement_known: Counter[int] = Counter()
    blade_combo_obs: dict[int, Counter[int]] = defaultdict(Counter)
    blade_combo_events: dict[int, dict[int, set[int]]] = defaultdict(lambda: defaultdict(set))
    blade_combo_first_place: dict[int, Counter[int]] = defaultdict(Counter)
    combo_reports: dict[int, Reports] = defaultdict(list)

    for ev, obs in qualifying:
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
        combo_reports[obs.combo_id].append((ev, obs))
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
            flags = combo_flags(comps, parts_by_id)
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
                    "events": report_citations(combo_reports[combo_id]),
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

    blades.sort(key=lambda blade: blade_rank_key(blade, sort))

    for idx, blade in enumerate(blades, start=1):
        blade["rank"] = idx

    return {
        **report.metadata,
        "denominator_definition": REPORT_SHARE_DEFINITION,
        "blades": blades,
    }
