"""PostgreSQL is the application database; tests may supply an isolated engine."""

import os
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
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


class RecommendationRecord(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    inputs: Mapped[dict] = mapped_column(JSON)
    output: Mapped[dict] = mapped_column(JSON)


def make_session_factory(url: str | None = None):
    engine = create_engine(url or database_url(), pool_pre_ping=True)
    return sessionmaker(engine, expire_on_commit=False)
