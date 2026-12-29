"""Manual operator publishing workflow for approved tournament evidence updates."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.combo_repository import combo_statistics, complete_combo_descriptors, explorer_catalog
from app.db import (
    Alias,
    Event,
    ImportRun,
    Observation,
    PartRecord,
    PublishedRefresh,
    SourcePart,
    utcnow,
)
from app.domain.assemblies import ASSEMBLY_RULESET
from app.domain.models import Part, normalize
from app.explorer_repository import combo_components_map, event_local_date
from app.imports.snapshot import Snapshot, SnapshotEvent, write_snapshot
from app.meta_repository import blade_statistics
from app.repository import (
    assembly_part,
    normalized_catalog_aliases,
    observation_eligible,
    resolve_part,
    stage_citation,
)
from app.wbo.client import Tournament
from app.wbo.friday import digest as collector_digest
from app.wbo.review import RESERVED_START, reviewed_part
from app.wbo.stages import parse_verifications

MAX_SNAPSHOT_BYTES = 20_000_000
PUBLISH_LOCK_NAME = "deck-scout-publish"
COMPARED_EVENT_FIELDS = (
    "wbo_event_id",
    "title",
    "occurred_at",
    "timezone",
    "format_code",
    "source_url",
    "first_battle_type",
    "finals_battle_type",
    "configuration_source_url",
    "combo_status",
    "raw",
)
DISALLOWED_LANES = {"evaluation", "extension", "unclassified"}
HEX64 = r"^[0-9a-f]{64}$"


def hosted_snapshot(snapshot: Snapshot) -> Snapshot:
    """Keep the original capture private and project only catalog and stage evidence."""
    projected = snapshot.model_copy(deep=True)
    for part in projected.parts:
        metadata = {"Name": part.name, "Aliases": part.aliases}
        for key in ("System", "Lifecycle", "LockChipClass"):
            if isinstance(part.raw.get(key), str):
                metadata[key] = part.raw[key]
        for key in ("RatchetIntegrated", "SimpleRatchetsOnly", "Simple", "Combined"):
            if isinstance(part.raw.get(key), bool):
                metadata[key] = part.raw[key]
        part.raw = metadata
    for event in projected.events:
        stage = event.raw.get("_deck_scout_stage_verification")
        event.raw = {}
        if isinstance(stage, dict):
            event.raw["_deck_scout_stage_verification"] = {
                key: stage[key]
                for key in ("verified_on", "method", "first_stage_label", "finals_stage_label")
                if isinstance(stage.get(key), str)
            }
    return projected


class PublishError(ValueError):
    """Raised when an approval manifest, snapshot, or verification check fails."""


class HoldResolution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: str = Field(pattern=HEX64)
    justification: str = Field(min_length=10, max_length=1000)


class ApprovalManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    source: Literal["wbo", "ai-athlete-cup"] = "wbo"
    approved_by: str = Field(min_length=2, max_length=120)
    approved_at: datetime
    reuse_basis: str = Field(min_length=10, max_length=2000)
    snapshot_sha256: str = Field(pattern=HEX64)
    approved_event_ids: list[str] = Field(min_length=1, max_length=500)
    held_event_ids: list[str] = Field(default_factory=list, max_length=5000)
    collector_receipt_sha256: str | None = Field(default=None, pattern=HEX64)
    stage_registry_sha256: str | None = Field(default=None, pattern=HEX64)
    approved_revisions: dict[str, str] = Field(default_factory=dict)
    approved_hold_resolutions: dict[str, dict[str, HoldResolution]] = Field(default_factory=dict)
    allow_removals: bool = False
    approved_removed_rows: dict[str, list[str]] = Field(default_factory=dict)
    allow_catalog_changes: bool = False
    approved_new_parts: list[str] = Field(default_factory=list, max_length=10000)
    approved_modified_parts: list[str] = Field(default_factory=list, max_length=10000)
    coverage_note: str | None = Field(default=None, max_length=500)

    @field_validator("approved_at")
    @classmethod
    def aware_approved_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Approval timestamp needs a timezone offset.")
        return value.astimezone(UTC)

    @field_validator("approved_event_ids")
    @classmethod
    def unique_approved_events(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Duplicate event IDs in approved_event_ids.")
        return value

    @model_validator(mode="after")
    def require_wbo_pins(self):
        if self.source == "wbo":
            if not self.collector_receipt_sha256:
                raise ValueError("WBO approval requires collector_receipt_sha256.")
            if not self.stage_registry_sha256:
                raise ValueError("WBO approval requires stage_registry_sha256.")
        for key, rev in self.approved_revisions.items():
            if not key.isdecimal() or int(key) < 1:
                raise ValueError("approved_revisions keys must be positive WBOEventID strings.")
            if len(rev) != 64 or any(c not in "0123456789abcdef" for c in rev):
                raise ValueError("approved_revisions values must be 64-char lowercase hex digests.")
        return self


@dataclass(frozen=True)
class PublishRequest:
    snapshot_bytes: bytes
    approval: ApprovalManifest
    collector_receipt_bytes: bytes | None = None
    stage_registry_bytes: bytes | None = None
    allow_synthetic: bool = False
    expected_source: str | None = "wbo"
    reviewed_candidates: dict[str, dict] | None = None


def check_not_reserved_date(occurred_at: datetime, timezone: str, label: str) -> None:
    utc_date = occurred_at.astimezone(UTC).date()
    local_date = occurred_at.astimezone(ZoneInfo(timezone)).date()
    if utc_date >= RESERVED_START or local_date >= RESERVED_START:
        raise PublishError(
            f"Reserved or extension-pending event date rejected for {label}: "
            f"utc={utc_date.isoformat()}, local={local_date.isoformat()}."
        )


def _collector_revision(report: dict, key: str) -> str:
    revision = report.get("revision")
    if isinstance(revision, str) and len(revision) == 64:
        return revision
    raise PublishError(f"Collector receipt entry for WBO {key} lacks a pinned revision digest.")


def _match_reviewed_candidate(
    event: SnapshotEvent, report: dict, candidate: dict | None, catalog: dict
):
    key = str(event.wbo_event_id)
    if not isinstance(candidate, dict):
        raise PublishError(f"Missing reviewed candidate for WBO {key}.")
    # The collector adds these storage fields only after hashing the review.
    review = {
        name: value
        for name, value in candidate.items()
        if name not in {"raw", "catalog", "captured_at"}
    }
    if collector_digest(review) != report.get("revision"):
        raise PublishError(f"Reviewed candidate revision mismatch for WBO {key}.")
    rows = sorted(
        (row.model_dump() for row in event.observations), key=lambda row: row["source_row_id"]
    )
    if (
        review.get("wbo_event_id") != event.wbo_event_id
        or review.get("local_id") != event.local_id
        or review.get("title") != event.title
        or review.get("source_url") != event.source_url
        or review.get("timezone") != event.timezone
        or datetime.fromisoformat(review["event_time"]) != event.occurred_at
        or review.get("event_date")
        != event.occurred_at.astimezone(ZoneInfo(event.timezone)).date().isoformat()
        or review.get("observations") != rows
        or review.get("lane") != "historical"
        or review.get("holds") != report.get("holds")
    ):
        raise PublishError(f"Snapshot differs from the reviewed candidate for WBO {key}.")
    # Observation IDs alone cannot establish the physical identity of a part.
    used = {f"{role}:{number}" for row in event.observations for role, number in row.parts.items()}
    if not used <= catalog.keys() or review.get("parts") != {k: catalog[k] for k in used}:
        raise PublishError(f"Snapshot parts differ from the reviewed candidate for WBO {key}.")


def _validate_wbo_receipt_and_stages(
    snapshot: Snapshot,
    approval: ApprovalManifest,
    collector_receipt_bytes: bytes | None,
    stage_registry_bytes: bytes | None,
    reviewed_candidates: dict[str, dict] | None,
) -> None:
    if not collector_receipt_bytes:
        raise PublishError("WBO publishing requires a pinned --collector-receipt file.")
    receipt_sha = sha256(collector_receipt_bytes).hexdigest()
    if receipt_sha != approval.collector_receipt_sha256:
        raise PublishError(
            f"Collector receipt SHA-256 mismatch: "
            f"expected {approval.collector_receipt_sha256}, got {receipt_sha}."
        )
    if not stage_registry_bytes:
        raise PublishError("WBO publishing requires a pinned --stages registry file.")
    stage_sha = sha256(stage_registry_bytes).hexdigest()
    if stage_sha != approval.stage_registry_sha256:
        raise PublishError(
            f"Stage registry SHA-256 mismatch: "
            f"expected {approval.stage_registry_sha256}, got {stage_sha}."
        )

    try:
        receipt = json.loads(collector_receipt_bytes.decode("utf-8"))
        verifications = parse_verifications(json.loads(stage_registry_bytes.decode("utf-8")))
    except Exception as exc:
        raise PublishError(f"Invalid collector receipt or stage registry: {exc}") from exc

    if receipt.get("status") != "complete":
        raise PublishError("A complete collector receipt is required.")
    receipt_reports = receipt.get("reports")
    if not isinstance(receipt_reports, dict):
        raise PublishError("Collector receipt is missing its reports mapping.")

    catalog = {}
    for entry in snapshot.parts:
        part = Part(entry.external_id, entry.kind, entry.name, entry.configuration)
        catalog[f"{entry.kind}:{entry.external_id}"] = reviewed_part(assembly_part(part, entry.raw))
    for event in snapshot.events:
        if event.wbo_event_id is None:
            raise PublishError(f"WBO event missing wbo_event_id: wbo:{event.local_id}.")
        key = str(event.wbo_event_id)
        report = receipt_reports.get(key)
        if not isinstance(report, dict):
            raise PublishError(
                f"Collector receipt has no entry for WBO {key} (local_id={event.local_id})."
            )
        lane = report.get("lane")
        if lane != "historical":
            raise PublishError(
                f"Collector lane {lane!r} blocked for WBO {key}; only 'historical' is publishable."
            )
        if report.get("status") in {"unavailable", "invalid"}:
            raise PublishError(f"Collector status {report.get('status')!r} blocked for WBO {key}.")
        if report.get("local_id") is not None and str(report["local_id"]) != event.local_id:
            raise PublishError(
                f"Collector local_id {report['local_id']!r} does not match "
                f"snapshot local_id {event.local_id!r} for WBO {key}."
            )
        expected_rev = approval.approved_revisions.get(key)
        actual_rev = _collector_revision(report, key)
        if expected_rev != actual_rev:
            raise PublishError(
                f"Collector revision mismatch for WBO {key}: "
                f"approval has {expected_rev!r}, receipt has {actual_rev!r}."
            )
        holds = sorted(set(report.get("holds") or []))
        if holds:
            resolutions = approval.approved_hold_resolutions.get(key, {})
            for hold in holds:
                res = resolutions.get(hold)
                if res is None or res.revision != actual_rev:
                    raise PublishError(
                        f"Unresolved collector hold {hold!r} for WBO {key} "
                        f"at revision {actual_rev}."
                    )

        _match_reviewed_candidate(event, report, (reviewed_candidates or {}).get(key), catalog)
        stage = verifications.get(event.wbo_event_id)
        if stage is None:
            raise PublishError(f"Stage registry has no verification for WBO {key}.")
        tournament = Tournament.model_validate(
            {
                "ID": int(event.local_id) if event.local_id.isdecimal() else 1,
                "WBOEventID": event.wbo_event_id,
                "Title": event.title,
                "Format": event.format_code,
                "EventTime": event.occurred_at.isoformat(),
                "MyBBLink": event.source_url,
            }
        )
        try:
            stage.match_event(tournament)
        except ValueError as exc:
            raise PublishError(str(exc)) from exc
        if (
            event.configuration_source_url != stage.source_url
            or event.first_battle_type != stage.first_battle_type
            or event.finals_battle_type != stage.finals_battle_type
        ):
            raise PublishError(
                f"Stage verification URL or battle types do not match snapshot for WBO {key}."
            )
        # Public citations must come from the pinned registry, even for snapshots
        # that lack the optional stage metadata in their original capture.
        verified = stage.model_dump(mode="json")
        supplied = event.raw.get("_deck_scout_stage_verification")
        if isinstance(supplied, dict) and any(
            value != verified.get(field) for field, value in supplied.items() if field in verified
        ):
            raise PublishError(f"Stage verification metadata differs for WBO {key}.")
        event.raw["_deck_scout_stage_verification"] = {
            field: value for field, value in verified.items() if value is not None
        }


def validate_publish_inputs(request: PublishRequest) -> tuple[Snapshot, str]:
    """Validate snapshot bytes, approval manifest, exclusions, collector receipt, and stages."""
    snapshot_bytes = request.snapshot_bytes
    approval = request.approval
    if len(snapshot_bytes) > MAX_SNAPSHOT_BYTES:
        raise PublishError("Snapshot exceeds the 20 MB publishing limit.")
    digest = sha256(snapshot_bytes).hexdigest()
    if digest != approval.snapshot_sha256:
        raise PublishError(
            f"Snapshot SHA-256 mismatch: expected {approval.snapshot_sha256}, got {digest}."
        )
    try:
        snapshot = Snapshot.model_validate_json(snapshot_bytes)
    except Exception as exc:
        raise PublishError(f"Invalid snapshot: {exc}") from exc
    if snapshot.synthetic and not request.allow_synthetic:
        raise PublishError("Synthetic snapshots are restricted to isolated rehearsals.")
    if request.expected_source is not None and snapshot.source != request.expected_source:
        raise PublishError(f"Expected source {request.expected_source!r}, got {snapshot.source!r}.")
    if snapshot.source != approval.source:
        raise PublishError(
            f"Approval source {approval.source!r} does not match snapshot {snapshot.source!r}."
        )
    if snapshot.reuse_basis != approval.reuse_basis:
        raise PublishError("Approval reuse_basis does not match the snapshot reuse_basis.")
    if not snapshot.events:
        raise PublishError("Snapshot contains no events to publish.")

    snapshot_ids = {event.local_id for event in snapshot.events}
    approved_ids = set(approval.approved_event_ids)
    if snapshot_ids != approved_ids:
        extra = sorted(snapshot_ids - approved_ids)
        missing = sorted(approved_ids - snapshot_ids)
        raise PublishError(
            f"Event set does not match approved_event_ids (extra={extra}, missing={missing})."
        )

    held_set = {str(item) for item in approval.held_event_ids}
    seen_wbo_ids: set[int] = set()
    for event in snapshot.events:
        label = f"{snapshot.source}:{event.local_id}"
        if event.local_id in held_set or (
            event.wbo_event_id is not None and str(event.wbo_event_id) in held_set
        ):
            raise PublishError(f"Held event cannot be published: {label}.")
        if event.wbo_event_id is not None:
            if event.wbo_event_id in seen_wbo_ids:
                raise PublishError(f"Duplicate WBO event ID in snapshot: {event.wbo_event_id}.")
            seen_wbo_ids.add(event.wbo_event_id)
        if event.combo_status not in {"available", "absent"}:
            raise PublishError(
                f"Only available or confirmed-absent reports may be published: "
                f"{label} has status {event.combo_status!r}."
            )
        if event.combo_status == "absent" and not approval.allow_removals:
            raise PublishError(
                f"Confirmed-absent event {label} requires explicit allow_removals approval."
            )
        if event.format_code != 10:
            raise PublishError(f"Unexpected format_code {event.format_code} for {label}.")
        check_not_reserved_date(event.occurred_at, event.timezone, label)

    if snapshot.source == "wbo":
        _validate_wbo_receipt_and_stages(
            snapshot,
            approval,
            request.collector_receipt_bytes,
            request.stage_registry_bytes,
            request.reviewed_candidates,
        )
    return hosted_snapshot(snapshot), digest


def compute_published_totals(session: Session) -> dict:
    """Compute public event/observation counts and check no reserved dates exist in storage."""
    events = list(session.scalars(select(Event)))
    for event in events:
        check_not_reserved_date(
            event.occurred_at, event.timezone, f"{event.source}:{event.local_id}"
        )
    eligible_events: set[int] = set()
    broader_events: set[int] = set()
    eligible_observations = 0
    broader_observations = 0
    eligible_dates: list[str] = []
    for event in events:
        if event.format_code != 10 or event.combo_status != "available":
            continue
        rows = list(session.scalars(select(Observation).where(Observation.event_id == event.id)))
        if not rows:
            continue
        broader_events.add(event.id)
        broader_observations += len(rows)
        local_date = event_local_date(event).isoformat()
        event_has_eligible = False
        for row in rows:
            if observation_eligible(event, row):
                eligible_observations += 1
                event_has_eligible = True
        if event_has_eligible:
            eligible_events.add(event.id)
            eligible_dates.append(local_date)
    return {
        "eligible_events": len(eligible_events),
        "eligible_observations": eligible_observations,
        "broader_events": len(broader_events),
        "broader_observations": broader_observations,
        "first_event_date": min(eligible_dates) if eligible_dates else None,
        "last_event_date": max(eligible_dates) if eligible_dates else None,
    }


def latest_published_refresh(session: Session) -> PublishedRefresh | None:
    return session.scalar(
        select(PublishedRefresh)
        .order_by(PublishedRefresh.published_at.desc(), PublishedRefresh.id.desc())
        .limit(1)
    )


def record_published_refresh(
    session: Session,
    *,
    source: str,
    snapshot_sha256: str,
    coverage_note: str | None = None,
) -> tuple[PublishedRefresh, bool]:
    """Idempotently record a published refresh row in the active transaction."""
    existing = session.scalar(
        select(PublishedRefresh).where(PublishedRefresh.snapshot_sha256 == snapshot_sha256)
    )
    if existing is not None:
        return existing, False
    totals = compute_published_totals(session)
    row = PublishedRefresh(
        source=source,
        snapshot_sha256=snapshot_sha256,
        published_at=utcnow(),
        eligible_events=totals["eligible_events"],
        eligible_observations=totals["eligible_observations"],
        broader_events=totals["broader_events"],
        broader_observations=totals["broader_observations"],
        first_event_date=totals["first_event_date"],
        last_event_date=totals["last_event_date"],
        coverage_note=coverage_note,
    )
    session.add(row)
    session.flush()
    return row, True


def _serialize_field(value):
    if isinstance(value, datetime):
        aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return aware.isoformat()
    return value


def _check_unique_wbo_identities(session: Session, snapshot: Snapshot) -> None:
    if snapshot.source != "wbo":
        return
    expected = {e.wbo_event_id: e.local_id for e in snapshot.events if e.wbo_event_id is not None}
    if not expected:
        return
    by_local_id = {local_id: wbo_id for wbo_id, local_id in expected.items()}
    for stored in session.scalars(
        select(Event).where(
            Event.source == "wbo",
            Event.wbo_event_id.in_(expected.keys()) | Event.local_id.in_(by_local_id.keys()),
        )
    ):
        if stored.local_id in by_local_id and stored.wbo_event_id != by_local_id[stored.local_id]:
            raise PublishError(
                f"WBO event ID conflict for local_id={stored.local_id!r}: "
                f"stored WBO ID={stored.wbo_event_id}, "
                f"snapshot WBO ID={by_local_id[stored.local_id]}."
            )
        if stored.local_id != expected[stored.wbo_event_id]:
            raise PublishError(
                f"WBO event ID conflict for {stored.wbo_event_id}: "
                f"stored local_id={stored.local_id!r}, "
                f"snapshot local_id={expected[stored.wbo_event_id]!r}."
            )


def _snapshot_catalog_state(session: Session, snapshot: Snapshot) -> dict[str, dict]:
    state: dict[str, dict] = {}
    for entry in snapshot.parts:
        key = f"{entry.kind}:{entry.external_id}"
        mapping = session.scalar(
            select(SourcePart).where(
                SourcePart.source == snapshot.source,
                SourcePart.kind == entry.kind,
                SourcePart.external_id == str(entry.external_id),
            )
        )
        part = session.get(PartRecord, mapping.part_id) if mapping else None
        if part is None:
            part = resolve_part(session, entry.kind, entry.name)
        if part is None:
            state[key] = {"mapped": False, "part": None}
            continue
        aliases = sorted(
            session.scalars(select(Alias.normalized_name).where(Alias.part_id == part.id))
        )
        state[key] = {
            "mapped": mapping is not None,
            "part": {
                "id": part.id,
                "name": part.name,
                "configuration": part.configuration,
                "metadata_json": part.metadata_json,
                "aliases": aliases,
            },
        }
    return state


def _diff_catalog(before: dict[str, dict], after: dict[str, dict]) -> dict:
    added: list[str] = []
    modified: list[dict] = []
    for key in sorted(after):
        prev = before[key]
        curr = after[key]
        if prev["part"] is None or not prev["mapped"]:
            added.append(key)
        if prev["part"] is not None and prev["part"] != curr["part"]:
            changed_fields = sorted(
                field for field in curr["part"] if prev["part"][field] != curr["part"][field]
            )
            modified.append({"part": key, "fields": changed_fields})
    return {"added": added, "modified": modified}


def _check_catalog_changes(approval: ApprovalManifest, catalog_changes: dict) -> None:
    added = catalog_changes["added"]
    modified = [item["part"] for item in catalog_changes["modified"]]
    if not added and not modified:
        return
    if not approval.allow_catalog_changes:
        raise PublishError(
            f"Unapproved catalog changes detected (added={added}, modified={modified}); "
            "set allow_catalog_changes=true and approve exact part keys."
        )
    unapproved_new = sorted(set(added) - set(approval.approved_new_parts))
    unapproved_mod = sorted(set(modified) - set(approval.approved_modified_parts))
    if unapproved_new or unapproved_mod:
        raise PublishError(
            f"Unapproved catalog part changes (new={unapproved_new}, modified={unapproved_mod})."
        )


def _snapshot_event_state(session: Session, source: str, local_ids: list[str]) -> dict[str, dict]:
    records, _ = explorer_catalog(session)
    components = combo_components_map(session)
    identities = {pid: (part.kind, part.normalized_name) for pid, part in records.items()}
    state: dict[str, dict] = {}
    events = list(
        session.scalars(select(Event).where(Event.source == source, Event.local_id.in_(local_ids)))
    )
    for event in events:
        rows = {}
        for obs in session.scalars(select(Observation).where(Observation.event_id == event.id)):
            parts = tuple(
                sorted(
                    (item["role"], identities[item["part_id"]][1])
                    for item in components[obs.combo_id]
                )
            )
            rows[obs.source_row_id] = {
                "placement": obs.placement,
                "first": obs.first,
                "finals": obs.finals,
                "parts": [list(pair) for pair in parts],
            }
        state[event.local_id] = {
            "fields": {f: _serialize_field(getattr(event, f)) for f in COMPARED_EVENT_FIELDS},
            "rows": rows,
        }
    return state


def _check_removals(approval: ApprovalManifest, event_diffs: list[dict]) -> None:
    for diff in event_diffs:
        removed = diff["removed_source_row_ids"]
        if not removed:
            continue
        if not approval.allow_removals:
            raise PublishError(
                f"Event {diff['local_id']} would remove rows {removed}; "
                "set allow_removals=true and list approved_removed_rows to proceed."
            )
        allowed = set(approval.approved_removed_rows.get(diff["local_id"], []))
        unapproved = sorted(set(removed) - allowed)
        if unapproved:
            raise PublishError(
                f"Event {diff['local_id']} would remove unapproved rows {unapproved}."
            )


def _diff_events(
    before: dict[str, dict], after: dict[str, dict], local_ids: list[str]
) -> list[dict]:
    diffs = []
    for local_id in sorted(local_ids):
        prev = before.get(local_id)
        curr = after[local_id]
        if prev is None:
            diffs.append(
                {
                    "local_id": local_id,
                    "wbo_event_id": curr["fields"]["wbo_event_id"],
                    "action": "create",
                    "field_changes": {},
                    "added_source_row_ids": sorted(curr["rows"]),
                    "removed_source_row_ids": [],
                    "changed_source_row_ids": [],
                }
            )
            continue
        field_changes = {
            field: {"from": prev["fields"][field], "to": curr["fields"][field]}
            for field in COMPARED_EVENT_FIELDS
            if prev["fields"][field] != curr["fields"][field]
        }
        prev_rows, curr_rows = prev["rows"], curr["rows"]
        added = sorted(set(curr_rows) - set(prev_rows))
        removed = sorted(set(prev_rows) - set(curr_rows))
        changed = sorted(
            rid for rid in set(prev_rows) & set(curr_rows) if prev_rows[rid] != curr_rows[rid]
        )
        action = "update" if (field_changes or added or removed or changed) else "unchanged"
        diffs.append(
            {
                "local_id": local_id,
                "wbo_event_id": curr["fields"]["wbo_event_id"],
                "action": action,
                "field_changes": field_changes,
                "added_source_row_ids": added,
                "removed_source_row_ids": removed,
                "changed_source_row_ids": changed,
            }
        )
    return diffs


def _check_incomplete_assemblies(session: Session, snapshot: Snapshot) -> None:
    records, descriptors = explorer_catalog(session)
    components = combo_components_map(session)
    complete = complete_combo_descriptors(components, records, descriptors)
    incomplete = [
        f"{event.local_id}:{obs.source_row_id}"
        for event in snapshot.events
        for obs in session.scalars(
            select(Observation)
            .join(Event, Event.id == Observation.event_id)
            .where(Event.source == snapshot.source, Event.local_id == event.local_id)
        )
        if obs.combo_id not in complete
    ]
    if incomplete:
        raise PublishError(f"Incomplete assemblies detected: {incomplete}.")


def acquire_publish_lock(session: Session) -> None:
    if session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
            {"name": PUBLISH_LOCK_NAME},
        )


def _verify_snapshot_in_session(session: Session, snapshot: Snapshot) -> dict:
    """Verify exact metadata, citations, assemblies, Explorer counts, and reserved exclusions."""
    totals = compute_published_totals(session)
    records, descriptors = explorer_catalog(session)
    components = combo_components_map(session)
    complete = complete_combo_descriptors(components, records, descriptors)
    mappings = {
        (row.kind, row.external_id): row.part_id
        for row in session.scalars(select(SourcePart).where(SourcePart.source == snapshot.source))
    }
    stored_aliases = set(session.execute(select(Alias.kind, Alias.part_id, Alias.normalized_name)))
    part_ids = {}
    for entry in snapshot.parts:
        key = f"{entry.kind}:{entry.external_id}"
        part_id = mappings.get((entry.kind, str(entry.external_id)))
        part = records.get(part_id)
        if part is None or part.kind != entry.kind or part.normalized_name != normalize(entry.name):
            raise PublishError(f"Catalog mapping mismatch for {key}.")
        # Only WBO writes the hosted catalog metadata shared across sources.
        if part.configuration != entry.configuration or (
            snapshot.source == "wbo" and part.metadata_json != entry.raw
        ):
            raise PublishError(f"Catalog metadata mismatch for {key}.")
        # Other sources and earlier imports may contribute additional aliases.
        aliases = normalized_catalog_aliases(entry.name, entry.abbreviation, entry.aliases)
        if any((entry.kind, part.id, alias) not in stored_aliases for alias in aliases):
            raise PublishError(f"Catalog alias mismatch for {key}.")
        part_ids[entry.kind, entry.external_id] = part.id

    expected_by_event = {}
    for event_entry in snapshot.events:
        stored = session.scalar(
            select(Event).where(
                Event.source == snapshot.source, Event.local_id == event_entry.local_id
            )
        )
        if stored is None:
            raise PublishError(f"Stored event missing after publish: {event_entry.local_id}.")
        for field in COMPARED_EVENT_FIELDS:
            actual_val = getattr(stored, field)
            expected_val = getattr(event_entry, field)
            if isinstance(actual_val, datetime) and isinstance(expected_val, datetime):
                actual_val = (
                    actual_val.replace(tzinfo=UTC)
                    if actual_val.tzinfo is None
                    else actual_val.astimezone(UTC)
                )
                expected_val = expected_val.astimezone(UTC)
            if actual_val != expected_val:
                raise PublishError(f"Stored field mismatch on {event_entry.local_id}.{field}.")
        actual_rows = list(
            session.scalars(select(Observation).where(Observation.event_id == stored.id))
        )
        actual_map = {row.source_row_id: row for row in actual_rows}
        expected_ids = {row.source_row_id for row in event_entry.observations}
        if set(actual_map) != expected_ids:
            raise PublishError(f"Observation row mismatch on {event_entry.local_id}.")
        for obs in event_entry.observations:
            stored_obs = actual_map[obs.source_row_id]
            if (stored_obs.placement, stored_obs.first, stored_obs.finals) != (
                obs.placement,
                obs.first,
                obs.finals,
            ):
                raise PublishError(
                    f"Observation metadata mismatch on {event_entry.local_id}:{obs.source_row_id}."
                )
            if stored_obs.combo_id not in complete:
                raise PublishError(
                    f"Incomplete assembly on {event_entry.local_id}:{obs.source_row_id}."
                )
            expected_parts = sorted(
                (role, part_ids.get((role, ext_id))) for role, ext_id in obs.parts.items()
            )
            actual_parts = sorted(
                (c["role"], c["part_id"]) for c in components[stored_obs.combo_id]
            )
            if actual_parts != expected_parts:
                raise PublishError(
                    f"Component mismatch on {event_entry.local_id}:{obs.source_row_id}."
                )
        expected_by_event[event_entry.local_id] = event_entry

    # Verify citations and totals through the real Explorer repositories.
    citations_verified = 0
    for dataset in ("eligible", "broader"):
        meta = blade_statistics(session, window="all", dataset=dataset)
        expected_event_total = totals[f"{dataset}_events"]
        expected_obs_total = totals[f"{dataset}_observations"]
        if (
            meta["distinct_events"] != expected_event_total
            or meta["denominator_observations"] != expected_obs_total
        ):
            raise PublishError(f"Explorer {dataset} totals disagree with stored observations.")
        seen_in_dataset = set()
        for blade in meta["blades"]:
            offset = 0
            while True:
                finder = combo_statistics(
                    session,
                    part_id=blade["part_id"],
                    window="all",
                    dataset=dataset,
                    limit=100,
                    offset=offset,
                )
                for combo in finder["combos"]:
                    for citation in combo["events"]:
                        if (
                            citation["source"] == snapshot.source
                            and citation["source_event_id"] in expected_by_event
                        ):
                            ev = expected_by_event[citation["source_event_id"]]
                            expected_date = (
                                ev.occurred_at.astimezone(ZoneInfo(ev.timezone)).date().isoformat()
                            )
                            if (
                                citation["url"] != ev.source_url
                                or citation["stage_source_url"] != ev.configuration_source_url
                                or citation["stage_verification"] != stage_citation(ev.raw)
                                or citation["event_date"] != expected_date
                            ):
                                raise PublishError(
                                    f"Explorer citation mismatch for {ev.local_id} ({dataset})."
                                )
                            citations_verified += 1
                        for row in citation["observations"]:
                            key = (
                                citation["source"],
                                citation["source_event_id"],
                                row["source_row_id"],
                            )
                            if key in seen_in_dataset:
                                raise PublishError(f"Duplicate Explorer row: {key}.")
                            seen_in_dataset.add(key)
                if not finder["has_more"]:
                    break
                offset += finder["limit"]
        if len(seen_in_dataset) != expected_obs_total:
            raise PublishError(f"Explorer {dataset} row coverage mismatch.")

    return {
        "totals": totals,
        "events_verified": len(snapshot.events),
        "citations_verified": citations_verified,
        "exclusions_verified": True,
        "scoring_ruleset": ASSEMBLY_RULESET.id,
    }


def evaluate_in_session(
    session: Session, snapshot: Snapshot
) -> tuple[dict, list[dict], dict, dict]:
    _check_unique_wbo_identities(session, snapshot)
    local_ids = [event.local_id for event in snapshot.events]
    before_catalog = _snapshot_catalog_state(session, snapshot)
    before_events = _snapshot_event_state(session, snapshot.source, local_ids)
    counts = write_snapshot(session, snapshot)
    _check_incomplete_assemblies(session, snapshot)
    after_catalog = _snapshot_catalog_state(session, snapshot)
    after_events = _snapshot_event_state(session, snapshot.source, local_ids)
    catalog_changes = _diff_catalog(before_catalog, after_catalog)
    event_diffs = _diff_events(before_events, after_events, local_ids)
    totals = compute_published_totals(session)
    return counts, event_diffs, catalog_changes, totals


def check_stale_replay(
    session: Session, snapshot_sha256: str, event_diffs: list[dict], catalog_changes: dict
) -> tuple[PublishedRefresh | None, bool]:
    """Reject replays that would overwrite newer evidence or catalog state."""
    existing = session.scalar(
        select(PublishedRefresh).where(PublishedRefresh.snapshot_sha256 == snapshot_sha256)
    )
    has_changes = bool(
        any(e["action"] != "unchanged" for e in event_diffs)
        or catalog_changes["added"]
        or catalog_changes["modified"]
    )
    if existing is not None and has_changes:
        raise PublishError("Stale replay would overwrite newer evidence or catalog state.")
    return existing, existing is not None and not has_changes


def preview_publish(factory: sessionmaker, request: PublishRequest) -> dict:
    """Validate and simulate an approved publish inside a rolled-back transaction."""
    snapshot, digest = validate_publish_inputs(request)
    approval = request.approval
    with factory() as session:
        before_totals = compute_published_totals(session)
        would_create, event_diffs, catalog_changes, projected_totals = evaluate_in_session(
            session, snapshot
        )
        check_stale_replay(session, digest, event_diffs, catalog_changes)
        _check_removals(approval, event_diffs)
        _check_catalog_changes(approval, catalog_changes)
        session.rollback()

    return {
        "mode": "preview",
        "source": snapshot.source,
        "snapshot_sha256": digest,
        "approved_by": approval.approved_by,
        "approved_at": approval.approved_at.isoformat(),
        "reuse_basis": approval.reuse_basis,
        "would_create": would_create,
        "before_totals": before_totals,
        "projected_totals": projected_totals,
        "catalog_changes": catalog_changes,
        "events": event_diffs,
        "exclusions_verified": True,
    }


def apply_publish(
    factory: sessionmaker,
    request: PublishRequest,
    *,
    confirm_sha256: str,
    after_write_hook=None,
) -> dict:
    """Apply an approved publish atomically under a writer lock with verification receipt."""
    snapshot, digest = validate_publish_inputs(request)
    approval = request.approval
    if confirm_sha256 != digest:
        raise PublishError(
            "Explicit --confirm-sha256 must match the exact approved snapshot SHA-256."
        )
    with factory.begin() as session:
        run = ImportRun(
            endpoint=f"publish-{snapshot.source}",
            parameters={"snapshot_sha256": digest, "approved_by": approval.approved_by},
        )
        session.add(run)
        session.flush()
        run_id = run.id
    try:
        with factory.begin() as session:
            acquire_publish_lock(session)
            counts, event_diffs, catalog_changes, _ = evaluate_in_session(session, snapshot)
            changed_events = [e for e in event_diffs if e["action"] != "unchanged"]
            _, is_replay = check_stale_replay(session, digest, event_diffs, catalog_changes)
            _check_removals(approval, event_diffs)
            _check_catalog_changes(approval, catalog_changes)
            if after_write_hook is not None:
                after_write_hook(session)
            verification = _verify_snapshot_in_session(session, snapshot)
            if is_replay:
                latest = latest_published_refresh(session)
                assert latest is not None
                refresh_id = latest.id
                published_at = _serialize_field(latest.published_at)
                refresh_created = False
                counts = {"parts_created": 0, "events_created": 0, "observations_created": 0}
            else:
                refresh, refresh_created = record_published_refresh(
                    session,
                    source=snapshot.source,
                    snapshot_sha256=digest,
                    coverage_note=approval.coverage_note,
                )
                refresh_id = refresh.id
                published_at = _serialize_field(refresh.published_at)
            run = session.get(ImportRun, run_id)
            run.status = "success"
            run.completed_at = utcnow()
            run.counts = counts
            run.parameters = {
                "snapshot_sha256": digest,
                "source": snapshot.source,
                "approved_by": approval.approved_by,
                "approved_at": approval.approved_at.isoformat(),
                "reuse_basis": approval.reuse_basis,
                "synthetic": snapshot.synthetic,
                "replay": is_replay,
                "refresh_id": refresh_id,
                "refresh_created": refresh_created,
            }
    except Exception as exc:
        with factory.begin() as session:
            run = session.get(ImportRun, run_id)
            run.status = "failed"
            run.completed_at = utcnow()
            run.error = str(exc)[:2000]
        raise

    return {
        "mode": "apply",
        "status": "verified",
        "source": snapshot.source,
        "snapshot_sha256": digest,
        "approved_by": approval.approved_by,
        "approved_at": approval.approved_at.isoformat(),
        "run_id": run_id,
        "refresh_id": refresh_id,
        "published_at": published_at,
        "replay": is_replay,
        "applied_counts": counts,
        "events_changed": len(changed_events),
        "catalog_changes": catalog_changes,
        "events": event_diffs,
        **verification,
    }


def verify_publish(factory: sessionmaker, request: PublishRequest) -> dict:
    """Read-only verification receipt for an already published snapshot."""
    snapshot, digest = validate_publish_inputs(request)
    with factory() as session:
        if session.get_bind().dialect.name == "postgresql":
            session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        _check_unique_wbo_identities(session, snapshot)
        verification = _verify_snapshot_in_session(session, snapshot)
        refresh = session.scalar(
            select(PublishedRefresh).where(PublishedRefresh.snapshot_sha256 == digest)
        )
        if refresh is None:
            raise PublishError(f"No published_refreshes record found for {digest}.")
        latest = latest_published_refresh(session)
        assert latest is not None
        return {
            "mode": "verify",
            "status": "verified",
            "source": snapshot.source,
            "snapshot_sha256": digest,
            "refresh_id": refresh.id,
            "published_at": _serialize_field(refresh.published_at),
            "latest_refresh_id": latest.id,
            "latest_published_at": _serialize_field(latest.published_at),
            **verification,
        }
