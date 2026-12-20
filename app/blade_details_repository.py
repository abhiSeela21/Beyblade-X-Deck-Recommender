"""Read-only specs and report coverage for a physical Blade."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.combo_repository import complete_combo_descriptors, explorer_catalog, explorer_part
from app.db import PartRecord, SourcePart
from app.explorer_repository import (
    Reports,
    combo_components_map,
    event_local_date,
    load_report_window,
    report_citations,
)
from app.meta_repository import REPORT_SHARE_DEFINITION, blade_rank_key

CATALOG_URL = "https://leagues.worldbeyblade.org/api/parts/x"
MINIMUM_TREND_EVENTS = 2
MINIMUM_TREND_OBSERVATIONS = 10


def _blade_specs(session: Session, record: PartRecord, descriptor: dict) -> dict:
    catalog_id = session.scalar(
        select(SourcePart.id).where(
            SourcePart.source == "wbo",
            SourcePart.kind == "blade",
            SourcePart.part_id == record.id,
        )
    )
    raw = (record.metadata_json or {}) if catalog_id is not None else {}
    system = descriptor["system"] or None
    aliases = raw.get("Aliases")
    return {
        "part_id": record.id,
        "name": record.name,
        "normalized_name": record.normalized_name,
        "configuration": descriptor["configuration"],
        "system": system,
        "aliases": (
            list(
                dict.fromkeys(
                    value for value in aliases if isinstance(value, str) and value.strip()
                )
            )
            if isinstance(aliases, list)
            else []
        ),
        "ratchet_integrated": raw.get("RatchetIntegrated"),
        "simple_ratchets_only": raw.get("SimpleRatchetsOnly"),
        "cx_modular": system in {"CX", "CXE"} if system else None,
        "source_url": CATALOG_URL if raw.get("Name") else None,
    }


def _event_count(reports: Reports) -> int:
    return len({event.id for event, _ in reports})


def _report_counts(reports: Reports) -> dict:
    return {
        "observation_count": len(reports),
        "distinct_events": _event_count(reports),
        "first_place_observations": sum(obs.placement == 1 for _, obs in reports),
        "placement_known_observations": sum(obs.placement is not None for _, obs in reports),
    }


def _share(count: int, denominator: int) -> float | None:
    return round(count / denominator * 100, 1) if denominator else None


def _build_breakdown(reports: Reports, complete: dict) -> dict:
    groups: dict[int, Reports] = defaultdict(list)
    for event, obs in reports:
        if obs.combo_id in complete:
            groups[obs.combo_id].append((event, obs))
    builds = [
        {
            **complete[combo_id],
            **_report_counts(group),
            "within_blade_share_pct": _share(len(group), len(reports)),
            "events": report_citations(group),
        }
        for combo_id, group in groups.items()
    ]
    builds.sort(key=lambda b: (-b["observation_count"], -b["distinct_events"], b["combo_id"]))
    complete_observations = sum(len(group) for group in groups.values())
    return {
        "denominator_observations": len(reports),
        "denominator_definition": (
            "All qualifying observations for this Blade in the selected dataset and date window."
        ),
        "complete_observations": complete_observations,
        "excluded_incomplete_observations": len(reports) - complete_observations,
        "builds": builds,
    }


def _period_start(day: date, *, weekly: bool) -> date:
    return day - timedelta(days=day.weekday()) if weekly else day.replace(day=1)


def _trend_series(
    reports: Reports,
    part_id: int,
    blade_by_combo: dict[int, int],
    window_start: date,
    window_end: date,
    *,
    weekly: bool,
) -> list[dict]:
    periods: dict[date, Reports] = defaultdict(list)
    event_days = {event.id: event_local_date(event) for event, _ in reports}
    for event, obs in reports:
        periods[_period_start(event_days[event.id], weekly=weekly)].append((event, obs))

    points = []
    period_start = _period_start(window_start, weekly=weekly)
    while period_start <= window_end:
        period_end = (
            period_start + timedelta(days=6)
            if weekly
            else period_start.replace(day=monthrange(period_start.year, period_start.month)[1])
        )
        group = periods.get(period_start, [])
        blade_reports = [
            (event, obs) for event, obs in group if blade_by_combo.get(obs.combo_id) == part_id
        ]
        events = _event_count(group)
        coverage = "no_reports"
        if group:
            coverage = (
                "sufficient"
                if events >= MINIMUM_TREND_EVENTS and len(group) >= MINIMUM_TREND_OBSERVATIONS
                else "sparse"
            )
        points.append(
            {
                "start_date": max(period_start, window_start).isoformat(),
                "end_date": min(period_end, window_end).isoformat(),
                "partial_period": period_start < window_start or period_end > window_end,
                "observation_count": len(blade_reports),
                "distinct_events": _event_count(blade_reports),
                "denominator_observations": len(group),
                "denominator_distinct_events": events,
                "share_pct": _share(len(blade_reports), len(group)),
                "coverage_status": coverage,
            }
        )
        if period_end >= window_end:
            break
        period_start = period_end + timedelta(days=1)
    return points


def blade_details(session: Session, *, part_id: int, window: str, dataset: str, sort: str) -> dict:
    records, descriptors = explorer_catalog(session)
    part = explorer_part(descriptors, part_id, "blade", "part_id")
    report = load_report_window(session, window=window, dataset=dataset)
    components = combo_components_map(session)
    blade_by_combo = {
        combo_id: component["part_id"]
        for combo_id, combo in components.items()
        for component in combo
        if component["role"] == "blade"
    }
    by_blade: dict[int, Reports] = defaultdict(list)
    for event, obs in report.observations:
        blade_id = blade_by_combo.get(obs.combo_id)
        if blade_id is not None:
            by_blade[blade_id].append((event, obs))
    ranked = [
        {**_report_counts(reports), "name": records[blade_id].name, "part_id": blade_id}
        for blade_id, reports in by_blade.items()
    ]
    ranked.sort(key=lambda blade: blade_rank_key(blade, sort))
    rank = next((i for i, blade in enumerate(ranked, 1) if blade["part_id"] == part_id), None)

    current = by_blade.get(part_id, [])
    all_imported = [
        (event, obs)
        for event, obs in report.all_imported_observations
        if blade_by_combo.get(obs.combo_id) == part_id
    ]
    first_date = min((event_local_date(event) for event, _ in all_imported), default=None)
    complete = complete_combo_descriptors(
        {obs.combo_id: components[obs.combo_id] for _, obs in current}, records, descriptors
    )
    trends = {"weekly": [], "monthly": []}
    if report.observations:
        start = date.fromisoformat(report.metadata["window_start"])
        end = date.fromisoformat(report.metadata["window_end"])
        trends = {
            "weekly": _trend_series(
                report.observations, part_id, blade_by_combo, start, end, weekly=True
            ),
            "monthly": _trend_series(
                report.observations, part_id, blade_by_combo, start, end, weekly=False
            ),
        }
    return {
        **report.metadata,
        "denominator_definition": REPORT_SHARE_DEFINITION,
        "blade": _blade_specs(session, records[part_id], part),
        "rank_scope": {"sort": sort, "ranked_blades": len(ranked)},
        "window_stats": {
            **_report_counts(current),
            "rank": rank,
            "share_pct": _share(len(current), report.metadata["denominator_observations"]),
        },
        "all_imported_stats": {
            "observation_count": len(all_imported),
            "distinct_events": _event_count(all_imported),
            "first_observed_event_date": first_date.isoformat() if first_date else None,
        },
        "build_breakdown": _build_breakdown(current, complete),
        "trends": {
            **trends,
            "minimum_distinct_events": MINIMUM_TREND_EVENTS,
            "minimum_observations": MINIMUM_TREND_OBSERVATIONS,
        },
    }
