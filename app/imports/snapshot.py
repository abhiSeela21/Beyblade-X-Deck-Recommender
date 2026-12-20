"""Explicit operator-verified snapshots, validated before the database transaction."""

from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import ComboRecord, Component, Event, ImportRun, Observation, utcnow
from app.domain.models import PartKind
from app.repository import catalog_part


def source_url(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or url.hostname
        not in {
            "worldbeyblade.org",
            "community.worldbeyblade.org",
            "leagues.worldbeyblade.org",
            "www.worldbeyblade.org",
            "bblovea.netlify.app",
        }
        or url.username
        or url.password
    ):
        raise ValueError("Use an HTTPS source URL on a reviewed tournament source host.")
    return value


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SnapshotPart(StrictModel):
    kind: PartKind
    external_id: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=120)
    abbreviation: str | None = None
    aliases: list[str] = Field(default_factory=list, max_length=100)
    configuration: Literal["conventional", "integrated", "combined", "modular", "unknown"] = (
        "conventional"
    )
    raw: dict = Field(default_factory=dict)


class SnapshotObservation(StrictModel):
    source_row_id: str = Field(min_length=1, max_length=120)
    placement: int | None = Field(default=None, ge=1)
    first: bool = False
    finals: bool = False
    parts: dict[PartKind, int] = Field(min_length=1)

    @field_validator("parts")
    @classmethod
    def positive_ids(cls, value):
        if any(part_id < 1 for part_id in value.values()):
            raise ValueError(
                "Physical component IDs must be positive; analytics buckets are not parts."
            )
        return value


class SnapshotEvent(StrictModel):
    local_id: str = Field(min_length=1, max_length=120)
    wbo_event_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=400)
    occurred_at: datetime
    timezone: str = "UTC"
    format_code: int = 10
    source_url: str
    first_battle_type: int | None = None
    finals_battle_type: int | None = None
    configuration_source_url: str | None = None
    combo_status: Literal["available", "absent", "pending", "upstream_failure"]
    observations: list[SnapshotObservation] = Field(default_factory=list, max_length=5000)
    raw: dict = Field(default_factory=dict)

    _source = field_validator("source_url")(source_url)

    @field_validator("configuration_source_url")
    @classmethod
    def configuration_source(cls, value):
        return source_url(value) if value is not None else value

    @field_validator("occurred_at")
    @classmethod
    def aware_date(cls, value):
        if value.tzinfo is None:
            raise ValueError("Event occurrence needs a timezone offset.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def consistent_report(self):
        if self.observations and self.combo_status != "available":
            raise ValueError("Only available reports may contain observations.")
        if self.combo_status == "available" and not self.observations:
            raise ValueError(
                "Available reports need observations; use absent for confirmed empty data."
            )
        if (self.first_battle_type is not None or self.finals_battle_type is not None) and (
            not self.configuration_source_url
        ):
            raise ValueError("Battle configuration needs a supporting source URL.")
        keys = [row.source_row_id for row in self.observations]
        if len(set(keys)) != len(keys):
            raise ValueError("Observation source row IDs must be unique within an event.")
        return self


class Snapshot(StrictModel):
    schema_version: Literal[1] = 1
    source: Literal["wbo", "ai-athlete-cup"] = "wbo"
    captured_at: datetime
    verification_note: str = Field(min_length=10, max_length=2000)
    reuse_basis: str = Field(min_length=10, max_length=2000)
    synthetic: bool = False
    parts: list[SnapshotPart] = Field(max_length=10000)
    events: list[SnapshotEvent] = Field(max_length=500)

    @field_validator("captured_at")
    @classmethod
    def capture_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Capture timestamp needs a timezone offset.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def unique_keys(self):
        for event in self.events:
            for url in (event.source_url, event.configuration_source_url):
                if url and (urlsplit(url).hostname == "bblovea.netlify.app") != (
                    self.source == "ai-athlete-cup"
                ):
                    raise ValueError("Event URL must match its reviewed source namespace.")
            if self.source != "wbo" and event.wbo_event_id is not None:
                raise ValueError("Non-WBO events cannot claim a WBO event ID.")
        keys = [(p.kind, p.external_id) for p in self.parts]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate typed source part IDs.")
        events = [e.local_id for e in self.events]
        if len(events) != len(set(events)):
            raise ValueError("Duplicate source event IDs.")
        return self


def write_snapshot(session: Session, snapshot: Snapshot) -> dict:
    from app.db import SourcePart

    counts = {"parts_created": 0, "events_created": 0, "observations_created": 0}
    for entry in snapshot.parts:
        existing = session.scalar(
            select(SourcePart).where(
                SourcePart.source == snapshot.source,
                SourcePart.kind == entry.kind,
                SourcePart.external_id == str(entry.external_id),
            )
        )
        catalog_part(
            session,
            entry.kind,
            entry.name,
            configuration=entry.configuration,
            source=snapshot.source,
            external_id=str(entry.external_id),
            abbreviation=entry.abbreviation,
            aliases=entry.aliases,
            raw=entry.raw if snapshot.source == "wbo" else None,
        )
        counts["parts_created"] += existing is None
    mapping = {
        (row.kind, int(row.external_id)): row.part_id
        for row in session.scalars(select(SourcePart).where(SourcePart.source == snapshot.source))
    }
    for entry in snapshot.events:
        event = session.scalar(
            select(Event).where(Event.source == snapshot.source, Event.local_id == entry.local_id)
        )
        if event is None:
            event = Event(source=snapshot.source, local_id=entry.local_id)
            session.add(event)
            counts["events_created"] += 1
        elif entry.combo_status in {"pending", "upstream_failure"}:
            # A failed fetch supplies no authoritative replacement metadata either.
            # Keep stage eligibility as well as the existing observation rows intact.
            continue
        for field in (
            "wbo_event_id",
            "title",
            "occurred_at",
            "timezone",
            "format_code",
            "source_url",
            "first_battle_type",
            "finals_battle_type",
            "configuration_source_url",
            "raw",
        ):
            if (
                field in {"first_battle_type", "finals_battle_type", "configuration_source_url"}
                and entry.configuration_source_url is None
            ):
                # The list API doesn't supply stage configuration. Its omission must
                # not wipe a separately source-verified mapping on a later refresh.
                continue
            value = getattr(entry, field)
            if field == "raw" and entry.configuration_source_url is None:
                value = dict(value)
                previous = (event.raw or {}).get("_deck_scout_stage_verification")
                if previous:
                    value["_deck_scout_stage_verification"] = previous
            setattr(event, field, value)
        # A failed/pending fetch must not hide or erase previously available evidence.
        if event.combo_status != "available" or entry.combo_status in {"available", "absent"}:
            event.combo_status = entry.combo_status
        session.flush()
        if entry.combo_status not in {"available", "absent"}:
            continue
        retained = []
        for observed in entry.observations:
            composition = []
            for kind, external_id in observed.parts.items():
                part_id = mapping.get((kind, external_id))
                if part_id is None:
                    raise ValueError(
                        f"Unresolved catalog reference: {kind}:{external_id} "
                        f"in event {entry.local_id!r}, row {observed.source_row_id!r}."
                    )
                composition.append((kind, part_id))
            composition.sort()
            key = "/".join(f"{role}:{part_id}" for role, part_id in composition)
            combo = session.scalar(select(ComboRecord).where(ComboRecord.composition_key == key))
            if combo is None:
                combo = ComboRecord(composition_key=key)
                session.add(combo)
                session.flush()
                session.add_all(
                    [
                        Component(combo_id=combo.id, role=role, part_id=part_id)
                        for role, part_id in composition
                    ]
                )
            row = session.scalar(
                select(Observation).where(
                    Observation.event_id == event.id,
                    Observation.source_row_id == observed.source_row_id,
                )
            )
            if row is None:
                row = Observation(event_id=event.id, source_row_id=observed.source_row_id)
                session.add(row)
                counts["observations_created"] += 1
            row.combo_id = combo.id
            row.placement, row.first, row.finals = (
                observed.placement,
                observed.first,
                observed.finals,
            )
            retained.append(observed.source_row_id)
        session.execute(
            delete(Observation).where(
                Observation.event_id == event.id, Observation.source_row_id.not_in(retained)
            )
        )
    return counts


def import_snapshot(factory: sessionmaker, data: dict, *, allow_synthetic: bool = False) -> dict:
    # Rejected records leave an audit entry, but never a partial evidence transaction.
    with factory.begin() as session:
        run = ImportRun(
            endpoint="snapshot", parameters={"schema_version": data.get("schema_version")}
        )
        session.add(run)
        session.flush()
        run_id = run.id
    try:
        snapshot = Snapshot.model_validate(data)
        if snapshot.synthetic and not allow_synthetic:
            raise ValueError("Synthetic evidence is allowed only in isolated tests.")
        with factory.begin() as session:
            counts = write_snapshot(session, snapshot)
            run = session.get(ImportRun, run_id)
            incomplete = any(
                event.combo_status in {"pending", "upstream_failure"} for event in snapshot.events
            )
            run.status = "partial" if incomplete else "success"
            run.completed_at, run.counts = utcnow(), counts
            run.parameters = {
                "schema_version": snapshot.schema_version,
                "source": snapshot.source,
                "captured_at": snapshot.captured_at.isoformat(),
                "verification_note": snapshot.verification_note,
                "reuse_basis": snapshot.reuse_basis,
                "synthetic": snapshot.synthetic,
            }
        return {"run_id": run_id, **counts}
    except Exception as exc:
        with factory.begin() as session:
            run = session.get(ImportRun, run_id)
            run.status, run.completed_at = "failed", utcnow()
            run.error = str(exc)[:2000]
        raise
