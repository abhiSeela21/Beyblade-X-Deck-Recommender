"""PostgreSQL is the application database; tests may supply an isolated engine."""

import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    false,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utcnow() -> datetime:
    return datetime.now(UTC)


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql+psycopg://scout:scout@127.0.0.1:5432/scout")


class Base(DeclarativeBase):
    pass


class PartRecord(Base):
    __tablename__ = "parts"
    __table_args__ = (UniqueConstraint("kind", "normalized_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(120))
    normalized_name: Mapped[str] = mapped_column(String(120))
    configuration: Mapped[str] = mapped_column(String(40), default="conventional")
    duplicate_group: Mapped[str] = mapped_column(String(160), default="")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)


class SourcePart(Base):
    __tablename__ = "source_parts"
    __table_args__ = (UniqueConstraint("source", "kind", "external_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(120))
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id"))


class Alias(Base):
    __tablename__ = "aliases"
    __table_args__ = (UniqueConstraint("kind", "normalized_name", "part_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    normalized_name: Mapped[str] = mapped_column(String(120))
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id"))


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("source", "local_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    local_id: Mapped[str] = mapped_column(String(120))
    wbo_event_id: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(400))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(100), default="UTC")
    format_code: Mapped[int] = mapped_column(Integer, default=10)
    source_url: Mapped[str] = mapped_column(String(1000))
    first_battle_type: Mapped[int | None] = mapped_column(Integer)
    finals_battle_type: Mapped[int | None] = mapped_column(Integer)
    configuration_source_url: Mapped[str | None] = mapped_column(String(1000))
    combo_status: Mapped[str] = mapped_column(String(30), default="pending")
    raw: Mapped[dict] = mapped_column(JSON, default=dict)


class ComboRecord(Base):
    __tablename__ = "combos"
    id: Mapped[int] = mapped_column(primary_key=True)
    composition_key: Mapped[str] = mapped_column(String(500), unique=True)


class Component(Base):
    __tablename__ = "combo_components"
    __table_args__ = (UniqueConstraint("combo_id", "role"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    combo_id: Mapped[int] = mapped_column(ForeignKey("combos.id"))
    role: Mapped[str] = mapped_column(String(30))
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id"))


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (UniqueConstraint("event_id", "source_row_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    source_row_id: Mapped[str] = mapped_column(String(120))
    combo_id: Mapped[int] = mapped_column(ForeignKey("combos.id"))
    placement: Mapped[int | None] = mapped_column(Integer)
    first: Mapped[bool] = mapped_column(Boolean, default=False)
    finals: Mapped[bool] = mapped_column(Boolean, default=False)


class ImportRun(Base):
    __tablename__ = "import_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    endpoint: Mapped[str] = mapped_column(String(200))
    parameters: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), default="pending")
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(String(2000))


class PublishedRefresh(Base):
    """Public metadata for the latest manually published evidence refresh."""

    __tablename__ = "published_refreshes"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    manifest_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    eligible_events: Mapped[int] = mapped_column(Integer)
    eligible_observations: Mapped[int] = mapped_column(Integer)
    broader_events: Mapped[int] = mapped_column(Integer)
    broader_observations: Mapped[int] = mapped_column(Integer)
    first_event_date: Mapped[str | None] = mapped_column(String(10))
    last_event_date: Mapped[str | None] = mapped_column(String(10))
    coverage_note: Mapped[str | None] = mapped_column(String(500))


class RecommendationRecord(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    inputs: Mapped[dict] = mapped_column(JSON)
    output: Mapped[dict] = mapped_column(JSON)


class HostedTraffic(Base):
    __tablename__ = "hosted_traffic"
    category: Mapped[str] = mapped_column(String(24), primary_key=True)
    visitor: Mapped[str] = mapped_column(String(64), primary_key=True)
    minute: Mapped[int]
    requests: Mapped[int]


class HostedProject(Base):
    __tablename__ = "hosted_projects"
    project_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    registration_open: Mapped[bool] = mapped_column(Boolean, server_default=false())
    registration_paused: Mapped[bool] = mapped_column(Boolean, server_default=false())


class HostedOwner(Base):
    __tablename__ = "hosted_owners"
    __table_args__ = (
        UniqueConstraint("project_id", "uid"),
        CheckConstraint("length(uid) > 0", name="hosted_uid_nonempty"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[str] = mapped_column(ForeignKey("hosted_projects.project_id"))
    uid: Mapped[str] = mapped_column(String(128))
    accepted: Mapped[bool] = mapped_column(Boolean, server_default=false())
    suspended: Mapped[bool] = mapped_column(Boolean, server_default=false())
    inventory_version: Mapped[int] = mapped_column(server_default="0")
    inventory_rows: Mapped[list] = mapped_column(JSON, server_default="[]")


class HostedDeletion(Base):
    """Restore marker independent of the removed account and Firebase identity."""

    __tablename__ = "hosted_deletions"
    owner_id: Mapped[UUID] = mapped_column(primary_key=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HostedSession(Base):
    __tablename__ = "hosted_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("hosted_owners.id", ondelete="CASCADE"), index=True
    )
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LocalAccount(Base):
    __tablename__ = "local_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    inventory_version: Mapped[int] = mapped_column(default=0)
    inventory_rows: Mapped[list] = mapped_column(JSON, default=list)


class LocalSession(Base):
    __tablename__ = "local_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("local_accounts.id", ondelete="CASCADE"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


def make_session_factory(url: str | None = None):
    engine = create_engine(url or database_url(), pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)
