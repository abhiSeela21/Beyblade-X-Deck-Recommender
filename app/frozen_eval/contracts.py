"""Reviewed collection contract and fail-closed post-freeze eligibility checks."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ROLES = ("blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def https_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Source links must be HTTPS URLs without embedded credentials.")
    return value


class Component(Record):
    role: Literal["blade", "ratchet", "bit", "lockChip", "overBlade", "assistBlade"]
    source_name: str = Field(min_length=1)
    normalized_name: str | None = None
    frozen_part_id: int | None = Field(default=None, gt=0)


class ReportedBuild(Record):
    raw_text: str = Field(min_length=1)
    configuration: Literal[
        "conventional", "simple", "integrated_blade", "combined_bit", "cx", "cxe", "unknown"
    ]
    components: list[Component] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def physical_layout(self):
        roles = [p.role for p in self.components]
        if len(set(roles)) != len(roles):
            raise ValueError("Duplicate physical component roles.")
        layouts = {
            "conventional": [{"blade", "ratchet", "bit"}],
            "simple": [{"blade", "ratchet", "bit"}],
            "integrated_blade": [{"blade", "bit"}],
            "combined_bit": [{"blade", "bit"}],
            "cx": [
                {"blade", "lockChip", "assistBlade", "ratchet", "bit"},
                {"blade", "lockChip", "assistBlade", "bit"},
            ],
            "cxe": [
                {"blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit"},
                {"blade", "lockChip", "overBlade", "assistBlade", "bit"},
            ],
        }
        if self.configuration != "unknown" and set(roles) not in layouts[self.configuration]:
            raise ValueError(
                "Incomplete or fabricated physical layout; integrated builds have no ratchet."
            )
        return self


class Stage(Record):
    id: str = Field(min_length=1)
    format: Literal["3on3", "other", "unknown"]
    evidence_url: str
    points: str | None = None
    stadium: str | None = None
    bracket: str | None = None
    restrictions: list[str] = Field(default_factory=list)
    uncertainty: str = Field(min_length=1)

    _url = field_validator("evidence_url")(https_url)


class Deck(Record):
    source_row_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1)
    placement: int | None = Field(default=None, gt=0)
    stage_ids: list[str] = Field(min_length=1)
    kind: Literal["registered_deck", "stage_report", "union_of_matches"]
    source_url: str
    builds: list[ReportedBuild] = Field(min_length=3, max_length=3)

    _url = field_validator("source_url")(https_url)


class CollectedEvent(Record):
    identity: str = Field(pattern=r"^[a-z][a-z0-9-]*:[^\s]+$")
    canonical_url: str
    event_date: date
    date_basis: Literal["actual_event_date"]
    date_precision: Literal["date", "timestamp"]
    occurred_at: datetime | None = None
    date_source_url: str
    organizer_id: str = Field(min_length=1)
    organizer_source_url: str
    division_or_edition: str = Field(min_length=1)
    report_scope: Literal["winner_only", "podium", "other_reported_finishers"]
    deduplication_note: str = Field(min_length=1)
    stages: list[Stage] = Field(min_length=1)
    decks: list[Deck] = Field(min_length=1)

    _urls = field_validator("canonical_url", "date_source_url", "organizer_source_url")(https_url)

    @model_validator(mode="after")
    def consistency(self):
        if self.date_precision == "timestamp":
            if self.occurred_at is None or self.occurred_at.utcoffset() is None:
                raise ValueError("Exact timestamps require an explicit timezone offset.")
            if self.occurred_at.date() != self.event_date:
                raise ValueError("Event date must match the source-local timestamp date.")
            if not timedelta(hours=-12) <= self.occurred_at.utcoffset() <= timedelta(hours=14):
                raise ValueError("Use a real source-local timezone offset.")
        elif self.occurred_at is not None:
            raise ValueError("Date-only reports must not claim an exact or placeholder timestamp.")
        stages = {stage.id: stage for stage in self.stages}
        if len(stages) != len(self.stages):
            raise ValueError("Duplicate stage IDs.")
        rows, players = set(), set()
        for deck in self.decks:
            if deck.source_row_id in rows or len(set(deck.stage_ids)) != len(deck.stage_ids):
                raise ValueError("Duplicate report row or repeated stage usage.")
            rows.add(deck.source_row_id)
            if set(deck.stage_ids) - stages.keys():
                raise ValueError("Deck usage references an unknown stage.")
            for stage_id in deck.stage_ids:
                pair = deck.player_id, stage_id
                if pair in players:
                    raise ValueError("Resolve duplicate player/stage reports before evaluation.")
                players.add(pair)
        if not any(
            deck.kind != "union_of_matches"
            and any(stages[s].format == "3on3" for s in deck.stage_ids)
            for deck in self.decks
        ):
            raise ValueError(
                "Qualifying events need a complete deck used in a confirmed 3on3 stage."
            )
        return self


class Discovery(Record):
    identity: str = Field(min_length=1)
    source_url: str
    disposition: Literal["included", "excluded", "pending"]
    reason: str = Field(min_length=1)

    _url = field_validator("source_url")(https_url)


class Batch(Record):
    schema_version: Literal[1]
    batch_id: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")
    synthetic: bool = False
    window_start: date
    window_end: date
    collection_completed_at: datetime
    complete_window: Literal[True]
    selection_method: str = Field(min_length=10)
    coverage_limitations: str = Field(min_length=10)
    all_qualifying_events_included: Literal[True]
    events: list[CollectedEvent] = Field(min_length=1, max_length=500)
    discovery_log: list[Discovery] = Field(min_length=1)

    @field_validator("complete_window", "all_qualifying_events_included", mode="before")
    @classmethod
    def explicit_attestation(cls, value):
        if value is not True:
            raise ValueError("Completeness attestations must be explicit JSON true values.")
        return value


def validate_batch(batch: Batch, frozen: dict, *, now: datetime) -> dict:
    """Read-only validation. No ranker or database is called here."""
    if batch.synthetic:
        raise ValueError("Synthetic batches cannot enter the independent evaluation pipeline.")
    if now.utcoffset() is None or batch.collection_completed_at.utcoffset() is None:
        raise ValueError("Validation and collection times must have timezone offsets.")
    if batch.window_start != date(2026, 12, 18) or batch.window_end < date(2026, 12, 31):
        raise ValueError("Use the protocol's complete December 18–31 window first.")
    if (batch.window_end - date(2026, 12, 31)).days % 7:
        raise ValueError("Extend only by complete seven-day windows.")
    latest_end = datetime.combine(batch.window_end + timedelta(days=1), time(12), UTC)
    if not latest_end <= batch.collection_completed_at <= now:
        raise ValueError(
            "The complete worldwide date window must have elapsed before collection closes."
        )
    training_ids = {event["identity"] for event in frozen["events"]}
    training_sources = {
        (event["url"].rstrip("/"), datetime.fromisoformat(event["date"]).date())
        for event in frozen["events"]
    }
    freeze_time = datetime.fromisoformat(frozen["frozen_at_utc"])
    catalog = {row[0]: row for row in frozen["catalog"]}
    identities, editions = set(), set()
    eligible, exclusions = {}, []
    counts = {
        "eligible_build_observations": 0,
        "conventional_build_observations": 0,
        "unsupported_build_observations": 0,
        "excluded_stage_or_union_builds": 0,
    }
    for event in batch.events:
        if (
            event.identity in training_ids
            or (event.canonical_url.rstrip("/"), event.event_date) in training_sources
        ):
            raise ValueError("Collected event overlaps frozen training provenance.")
        if event.identity in identities:
            raise ValueError("Duplicate canonical event identity.")
        identities.add(event.identity)
        edition = event.canonical_url.rstrip("/"), event.event_date, event.division_or_edition
        if edition in editions:
            raise ValueError("Duplicate edition/repost of a canonical source.")
        editions.add(edition)
        if not batch.window_start <= event.event_date <= batch.window_end:
            raise ValueError("Event is outside the selected complete window.")
        if (
            event.occurred_at is not None
            and not freeze_time < event.occurred_at <= batch.collection_completed_at
        ):
            raise ValueError("Event timestamp is not a completed post-freeze occurrence.")
        stages = {stage.id: stage.format for stage in event.stages}
        for deck in event.decks:
            qualifying = deck.kind != "union_of_matches" and any(
                stages[s] == "3on3" for s in deck.stage_ids
            )
            if qualifying:
                ids = [
                    c.frozen_part_id
                    for b in deck.builds
                    for c in b.components
                    if c.frozen_part_id is not None and c.role != "lockChip"
                ]
                if len(ids) != len(set(ids)):
                    raise ValueError(
                        "A complete 3on3 deck repeats a mapped non-lock-chip part; "
                        "do not present a union of match builds as one deck."
                    )
            for number, build in enumerate(deck.builds):
                known = []
                for component in build.components:
                    if component.frozen_part_id is None:
                        continue
                    row = catalog.get(component.frozen_part_id)
                    if (
                        row is None
                        or row[1] != component.role
                        or component.normalized_name != row[2]
                    ):
                        raise ValueError(
                            "Part mapping must match a typed, named frozen catalog identity."
                        )
                    known.append(row)
                if build.configuration == "conventional" and any(
                    row[3] != "conventional" for row in known
                ):
                    raise ValueError(
                        "Unsupported/integrated parts cannot be flattened into conventional builds."
                    )
                expected = {
                    "integrated_blade": ("blade", "integrated"),
                    "combined_bit": ("bit", "combined"),
                    "cx": ("blade", "modular"),
                    "cxe": ("blade", "modular"),
                }
                if build.configuration in expected:
                    role, config = expected[build.configuration]
                    if any(row[1] == role and row[3] != config for row in known):
                        raise ValueError(
                            "Declared construction conflicts with a mapped frozen part."
                        )
                if build.configuration != "unknown":
                    roles = {component.role for component in build.components}
                    known_bit = next((row for row in known if row[1] == "bit"), None)
                    if known_bit and known_bit[3] == "combined" and "ratchet" in roles:
                        raise ValueError("Combined bits cannot include a separate ratchet.")
                    if build.configuration in {"cx", "cxe"} and "ratchet" not in roles:
                        if known_bit is None or known_bit[3] != "combined":
                            raise ValueError(
                                "A modular build without a ratchet needs a mapped combined bit; "
                                "preserve uncertain construction as unknown."
                            )
                key = None
                reason = None
                if not qualifying:
                    reason = "union_of_matches_or_unverified_non_3on3_usage"
                    counts["excluded_stage_or_union_builds"] += 1
                else:
                    counts["eligible_build_observations"] += 1
                    if build.configuration != "conventional":
                        reason = "unsupported_frozen_build_configuration"
                    elif len(known) != 3:
                        reason = "unmapped_parts_outside_frozen_catalog"
                    if reason:
                        counts["unsupported_build_observations"] += 1
                    else:
                        counts["conventional_build_observations"] += 1
                        by_role = {c.role: c.frozen_part_id for c in build.components}
                        key = tuple(by_role[role] for role in ("blade", "ratchet", "bit"))
                        eligible.setdefault(key, set()).add(event.identity)
                if reason:
                    exclusions.append(
                        {
                            "event": event.identity,
                            "row": deck.source_row_id,
                            "build_index": number,
                            "reason": reason,
                        }
                    )
    included = [entry for entry in batch.discovery_log if entry.disposition == "included"]
    if any(entry.disposition == "pending" for entry in batch.discovery_log):
        raise ValueError("Resolve pending discovery classifications before evaluation.")
    if len(included) != len(identities) or {entry.identity for entry in included} != identities:
        raise ValueError("Discovery inclusions must match every qualifying event exactly once.")
    event_urls = {event.identity: event.canonical_url for event in batch.events}
    if any(entry.source_url != event_urls[entry.identity] for entry in included):
        raise ValueError("Discovery source must match the event's canonical source.")
    if len(batch.events) < 10 or len({e.organizer_id for e in batch.events}) < 5:
        raise ValueError(
            "Independent evaluation requires at least 10 verified events and 5 organizers."
        )
    end = date(2026, 12, 31)
    while end < batch.window_end:
        earlier = [e for e in batch.events if e.event_date <= end]
        if len(earlier) >= 10 and len({e.organizer_id for e in earlier}) >= 5:
            raise ValueError(
                "Use the earliest complete window meeting the event/organizer targets."
            )
        end += timedelta(days=7)
    return {
        "counts": counts,
        "exclusions": exclusions,
        "eligible": [
            {"parts": list(key), "events": sorted(events)}
            for key, events in sorted(eligible.items())
        ],
        "event_organizers": {event.identity: event.organizer_id for event in batch.events},
    }
