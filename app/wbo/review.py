"""Prepare local review records from complete WBO reports, without importing them."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.domain.assemblies import ASSEMBLY_RULESET, Build, build_errors
from app.domain.models import Part, normalize
from app.imports.snapshot import SnapshotObservation
from app.repository import assembly_part
from app.wbo.client import Catalog, CatalogPart, Tournament, WinningCombos
from app.wbo.mapping import PART_ARRAYS, PART_ROLES, configuration, observations_from_report
from app.wbo.urls import event_source_url

RESERVED_START = date(2026, 12, 18)
RESERVED_END = date(2026, 12, 31)


def catalog_index(catalog: Catalog):
    index = {}
    for array, kind in PART_ARRAYS.items():
        for raw in catalog.model_dump(by_alias=True).get(array, []):
            item = CatalogPart.model_validate(raw)
            key = kind, item.id
            if key in index:
                raise ValueError("Duplicate typed catalog ID")
            part = Part(
                item.id,
                kind,
                item.name,
                configuration(kind, raw),
                catalog_available=raw.get("Lifecycle") == "available",
            )
            index[key] = assembly_part(part, raw)
    return index


def occurrence(event, now, holds):
    try:
        when = datetime.fromisoformat(event.event_time)
        if when.tzinfo is None or when > now:
            raise ValueError
        local = when.astimezone(ZoneInfo(event.model_extra["EventTimezone"])).date()
    except (ValueError, TypeError, KeyError, ZoneInfoNotFoundError):
        holds.add("uncertain_date")
        return None, "unclassified"
    utc = when.astimezone(UTC).date()
    if (local < RESERVED_START) != (utc < RESERVED_START):
        holds.add("uncertain_date")
    if max(local, utc) < RESERVED_START:
        return local.isoformat(), "historical"
    if min(local, utc) <= RESERVED_END:
        return local.isoformat(), "evaluation"
    # Never release an extension automatically. The endpoint depends on reviewed counts.
    holds.add("extension_pending")
    return local.isoformat(), "extension"


def review(event: Tournament, report: WinningCombos, index, stages, previous, now):
    holds = set()
    day, lane = occurrence(event, now, holds)
    event_id = event.wbo_event_id
    if previous and previous["lane"] != "historical" and lane == "historical":
        holds.add("date_correction")
        lane = previous["lane"]
    try:
        url = event_source_url(event.model_extra.get("MyBBLink"), event_id)
        if not event.model_extra.get("MyBBLink") or "bblovea.netlify.app" in url:
            raise ValueError
    except ValueError:
        holds.add("unverified_source")
        url = None
    if normalize(event.title) != normalize(report.tournament_title):
        holds.add("title_mismatch")
    stage = stages.get(event_id)
    if stage:
        try:
            stage.match_event(event)
        except ValueError:
            stage = None
    if not stage:
        holds.add("unverified_stage")

    rows = sorted(observations_from_report(report), key=lambda row: row["source_row_id"])
    if not rows:
        holds.add("empty_report")
    ids = {row["source_row_id"] for row in rows}
    if len(ids) != len(rows):
        holds.add("duplicate_row")
    parts = {}
    players = {}
    for combo, row in zip(sorted(report.combos, key=lambda c: str(c.id)), rows, strict=True):
        if "_local_player" in combo.model_extra:
            players[row["source_row_id"]] = combo.model_extra["_local_player"]
        try:
            SnapshotObservation.model_validate(row)
        except ValueError:
            holds.add("invalid_observation")
        if not row["placement"]:
            holds.add("missing_placement")
        if (
            not (combo.first or combo.finals)
            or not stage
            or (combo.first and stage.first_battle_type != 1)
            or (combo.finals and stage.finals_battle_type != 1)
        ):
            holds.add("unverified_stage")
        build = []
        for field, role in PART_ROLES.items():
            item = combo.model_dump(by_alias=True).get(field)
            if item is None:
                continue
            part = index.get((role, item["ID"]))
            if not part or normalize(part.name) != normalize(item["Name"]):
                holds.add("missing_mapping")
                continue
            parts[f"{role}:{part.id}"] = {
                "name": part.name,
                "configuration": part.configuration,
                "system": part.system,
            }
            build.append(part)
        if build_errors(Build(tuple(build)), ASSEMBLY_RULESET):
            holds.add("ambiguous_build")

    removed = sorted(set(previous["row_ids"]) - ids) if previous else []
    if removed:
        holds.add("destructive_correction")
    if previous and previous["local_id"] != str(event.local_id):
        holds.add("identity_change")
    return {
        "wbo_event_id": event_id,
        "local_id": str(event.local_id),
        "title": event.title,
        "event_time": event.event_time,
        "timezone": event.model_extra.get("EventTimezone"),
        "event_date": day,
        "source_url": url,
        "lane": lane,
        "holds": sorted(holds),
        "stage": stage.model_dump(mode="json") if stage else None,
        "parts": parts,
        "observations": rows,
        "anonymous_players": players,
        "removed_source_row_ids": removed,
    }
