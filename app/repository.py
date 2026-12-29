"""Typed catalog identities and auditable, distinct-event evidence retrieval."""

from collections import Counter, defaultdict
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Alias, Component, Event, ImportRun, Observation, PartRecord, SourcePart
from app.domain.assemblies import ROLES, AssemblyPart
from app.domain.inventory import InventoryRow
from app.domain.models import Evidence, Part, normalize


def resolve_part(session: Session, kind: str, name: str) -> PartRecord | None:
    normal = normalize(name)
    ids = set(
        session.scalars(
            select(Alias.part_id).where(Alias.kind == kind, Alias.normalized_name == normal)
        )
    )
    ids.update(
        session.scalars(
            select(PartRecord.id).where(
                PartRecord.kind == kind, PartRecord.normalized_name == normal
            )
        )
    )
    if len(ids) > 1:
        raise ValueError(f"Ambiguous {kind} alias: {name}. Use the full catalog name.")
    return session.get(PartRecord, next(iter(ids))) if ids else None


def normalized_catalog_aliases(name, abbreviation, aliases):
    return {normalize(value) for value in (name, abbreviation, *(aliases or [])) if value}


def catalog_part(
    session: Session,
    kind: str,
    name: str,
    *,
    configuration: str = "conventional",
    source: str | None = None,
    external_id: str | None = None,
    abbreviation: str | None = None,
    aliases: list[str] | None = None,
    raw: dict | None = None,
) -> PartRecord:
    part = None
    if source is not None and external_id is not None:
        key = session.scalar(
            select(SourcePart).where(
                SourcePart.source == source,
                SourcePart.kind == kind,
                SourcePart.external_id == str(external_id),
            )
        )
        if key:
            part = session.get(PartRecord, key.part_id)
    if part is None:
        part = resolve_part(session, kind, name)
    if part is None:
        part = PartRecord(
            kind=kind,
            name=name,
            normalized_name=normalize(name),
            configuration=configuration,
            metadata_json=raw or {},
        )
        session.add(part)
        session.flush()
    else:
        # Preserve an unsupported marker when the new source supplies no stronger metadata.
        if configuration != "conventional":
            part.configuration = configuration
        if raw is not None:
            part.metadata_json = raw
    if source is not None and external_id is not None:
        key = session.scalar(
            select(SourcePart).where(
                SourcePart.source == source,
                SourcePart.kind == kind,
                SourcePart.external_id == str(external_id),
            )
        )
        if key is None:
            conflicting = session.scalar(
                select(SourcePart).where(
                    SourcePart.source == source,
                    SourcePart.kind == kind,
                    SourcePart.part_id == part.id,
                )
            )
            if conflicting:
                raise ValueError(f"Two {source} IDs resolve to {name}; review this mapping.")
            session.add(
                SourcePart(source=source, kind=kind, external_id=str(external_id), part_id=part.id)
            )
    for normal in normalized_catalog_aliases(name, abbreviation, aliases):
        if not session.scalar(
            select(Alias).where(
                Alias.kind == kind, Alias.normalized_name == normal, Alias.part_id == part.id
            )
        ):
            session.add(Alias(kind=kind, normalized_name=normal, part_id=part.id))
    session.flush()
    return part


def import_inventory(session: Session, rows: list[InventoryRow]) -> list[dict]:
    result = []
    for row in rows:
        part = catalog_part(session, row.kind, row.name, configuration=row.configuration)
        result.append({"part_id": part.id, "quantity": row.quantity})
    return result


def preview_inventory(session: Session, rows: list[InventoryRow]) -> list[dict]:
    """Match existing parts only. Ambiguous aliases and collisions need review."""
    matches = []
    for item in rows:
        try:
            part = resolve_part(session, item.kind, item.name)
        except ValueError:
            part = None
        matches.append(part.id if part is not None else None)
    counts = Counter(matches)
    return [
        {
            "part_id": match if counts[match] == 1 else None,
            "kind": item.kind,
            "name": item.name,
            "quantity": item.quantity,
        }
        for item, match in zip(rows, matches, strict=True)
    ]


def parts_list(session: Session) -> list[Part]:
    catalog_ids = set(session.scalars(select(SourcePart.part_id).where(SourcePart.source == "wbo")))
    return [
        Part(
            p.id,
            p.kind,
            p.name,
            p.configuration,
            p.duplicate_group,
            catalog_name=p.metadata_json.get("Name") if p.id in catalog_ids else None,
            catalog_available=(
                p.id in catalog_ids and p.metadata_json.get("Lifecycle") == "available"
            ),
        )
        for p in session.scalars(select(PartRecord).order_by(PartRecord.kind, PartRecord.name))
    ]


def stage_citation(raw: dict | None) -> dict | None:
    stage = (raw or {}).get("_deck_scout_stage_verification")
    if isinstance(stage, dict):
        stage = {
            key: stage[key]
            for key in ("verified_on", "first_stage_label", "finals_stage_label")
            if key in stage
        }
    return stage


def event_dict(event: Event) -> dict:
    return {
        "event_id": event.id,
        "title": event.title,
        "url": event.source_url,
        "date": event.occurred_at.isoformat(),
        "wbo_event_id": event.wbo_event_id,
        "stage_source_url": event.configuration_source_url,
        "stage_verification": stage_citation(event.raw),
    }


def assembly_part(part: Part, raw: dict) -> AssemblyPart:
    """Project catalog metadata without changing stored or frozen classifications."""
    from app.wbo.mapping import configuration

    fields = asdict(part)
    # Older/synthetic conventional rows may lack the assembly metadata fields.
    if any(key in raw for key in ("System", "RatchetIntegrated", "Combined", "Simple")):
        fields["configuration"] = configuration(part.kind, raw)
    if part.kind in {"lockChip", "overBlade", "assistBlade"}:
        fields["configuration"] = "modular"
    if part.kind == "ratchet" and raw.get("Simple") is True:
        fields["configuration"] = "simple"
    if (
        part.kind == "blade"
        and raw.get("SimpleRatchetsOnly") is True
        and raw.get("RatchetIntegrated") is False
    ):
        fields["configuration"] = "simple_only"
    return AssemblyPart(
        **fields,
        system=raw.get("System", ""),
        lock_chip_class=raw.get("LockChipClass", ""),
        ratchet_integrated=raw.get("RatchetIntegrated"),
        combined=raw.get("Combined"),
        simple=raw.get("Simple"),
        simple_ratchets_only=raw.get("SimpleRatchetsOnly"),
    )


def application_parts(session: Session) -> list[AssemblyPart]:
    records = {p.id: p for p in session.scalars(select(PartRecord))}
    return [
        assembly_part(part, records[part.id].metadata_json if part.catalog_name is not None else {})
        for part in parts_list(session)
    ]


def observation_eligible(event: Event, observation: Observation) -> bool:
    return bool(event.configuration_source_url) and (
        (observation.first and event.first_battle_type == 1)
        or (observation.finals and event.finals_battle_type == 1)
    )


def event_observations(session: Session, event: Event) -> list[dict]:
    result = []
    rows = session.scalars(
        select(Observation).where(Observation.event_id == event.id).order_by(Observation.id)
    )
    for row in rows:
        components = session.execute(
            select(Component.role, PartRecord.name)
            .join(PartRecord, Component.part_id == PartRecord.id)
            .where(Component.combo_id == row.combo_id)
            .order_by(Component.role)
        )
        result.append(
            {
                "source_row_id": row.source_row_id,
                "combo_id": row.combo_id,
                "placement": row.placement,
                "first": row.first,
                "finals": row.finals,
                "eligible_3on3": observation_eligible(event, row),
                "components": [{"role": role, "name": name} for role, name in components],
            }
        )
    return result


def load_evidence(
    session: Session, *, include_assemblies: bool = False, include_sync: bool = True
) -> Evidence:
    evidence = Evidence()
    components: dict[int, dict[str, int]] = defaultdict(dict)
    for row in session.scalars(select(Component)):
        components[row.combo_id][row.role] = row.part_id
    # Dicts deduplicate player/stage/placement observations inside each event.
    eligible: dict[tuple, dict[int, dict]] = defaultdict(dict)
    broader: dict[tuple, dict[int, dict]] = defaultdict(dict)
    eligible_events, broader_events = set(), set()
    events = list(session.scalars(select(Event).order_by(Event.occurred_at.desc(), Event.id)))
    evidence.coverage = dict(Counter(event.combo_status for event in events))
    dates = []
    for event in events:
        if event.format_code != 10 or event.combo_status != "available":
            continue
        for observation in session.scalars(
            select(Observation).where(Observation.event_id == event.id)
        ):
            roles = components.get(observation.combo_id, {})
            stage_confirmed = observation_eligible(event, observation)
            broader_events.add(event.id)
            if stage_confirmed:
                eligible_events.add(event.id)
                dates.append(event.occurred_at.isoformat())
            # Modular observations remain stored, but cannot be matched to 3-part combos.
            layouts = [{"blade", "ratchet", "bit"}]
            if include_assemblies:
                layouts += [
                    {"blade", "bit"},
                    {"blade", "lockChip", "assistBlade", "ratchet", "bit"},
                    {"blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit"},
                    {"blade", "lockChip", "assistBlade", "bit"},
                    {"blade", "lockChip", "overBlade", "assistBlade", "bit"},
                ]
            if set(roles) not in layouts:
                continue
            key = tuple(roles[role] for role in ROLES if role in roles)
            if stage_confirmed:
                eligible[key][event.id] = event_dict(event)
            else:
                broader[key][event.id] = event_dict(event)
    evidence.eligible = {key: list(value.values()) for key, value in eligible.items()}
    evidence.broader = {key: list(value.values()) for key, value in broader.items()}
    evidence.eligible_events = len(eligible_events)
    evidence.broader_events = len(broader_events)
    if dates:
        evidence.first_event, evidence.last_event = min(dates), max(dates)
    if not include_sync:
        return evidence
    sync = session.scalar(
        select(ImportRun)
        .where(ImportRun.status.in_(["success", "partial"]), ImportRun.endpoint != "inventory")
        .order_by(ImportRun.completed_at.desc())
    )
    evidence.last_sync = sync.completed_at.isoformat() if sync and sync.completed_at else None
    return evidence
