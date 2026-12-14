"""Source-independent inventory, rules, and recommendation contracts."""

import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PartKind = Literal["blade", "ratchet", "bit", "lockChip", "overBlade", "assistBlade"]
STANDARD_RULESET_ID = "wbo-x-3on3-standard-2026-12-14"


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


@dataclass(frozen=True)
class Part:
    id: int
    kind: str
    name: str
    configuration: str = "conventional"
    duplicate_group: str = ""
    catalog_name: str | None = None
    catalog_available: bool = False

    @property
    def identity(self) -> str:
        name = normalize(self.catalog_name or self.name)
        if self.kind == "blade":
            name = name.removesuffix("version20")
            if name in {"tyrannobeatjurassicworldversion", "trex"}:
                name = "tyrannobeat"
            if name in {"lightningldragorapidhittype", "lightningldragouppertype"}:
                name = "lightningldrago"
        return self.duplicate_group or f"{self.kind}:{name}"


class InventoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part_id: int = Field(gt=0)
    quantity: int = Field(ge=0, le=99)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inventory: list[InventoryItem] = Field(max_length=300)
    ruleset: str = STANDARD_RULESET_ID
    allow_provisional: bool = False


@dataclass(frozen=True)
class Ruleset:
    id: str = "wbo-x-conventional-draft-1"
    name: str = "WBO X 3on3 · conventional components (draft)"
    verified: bool = False
    source_url: str = "https://worldbeyblade.org/rules/beyblade-x-rules/"
    note: str = (
        "Current full rules have not been verified. Preview applies three distinct blades, "
        "ratchets, and bits; it is not a WBO legality certification."
    )
    reviewed_on: str | None = None
    requires_catalog: bool = False
    banned_parts: tuple[str, ...] = ()


DRAFT_RULESET = Ruleset()
RULESET = Ruleset(
    id=STANDARD_RULESET_ID,
    name="WBO X 3on3 base rules · conventional parts",
    verified=True,
    reviewed_on="2026-12-14",
    requires_catalog=True,
    banned_parts=("bit:metalneedle", "bit:mn"),
    note=(
        "Checks base deck construction for conventional catalog parts. "
        "Check physical condition, authenticity, modifications and any optional event rules "
        "with the event judge."
    ),
)


@dataclass(frozen=True)
class Combo:
    blade: Part
    ratchet: Part
    bit: Part

    @property
    def key(self) -> tuple[int, int, int]:
        return self.blade.id, self.ratchet.id, self.bit.id

    @property
    def parts(self) -> tuple[Part, ...]:
        return self.blade, self.ratchet, self.bit

    @property
    def label(self) -> str:
        return f"{self.blade.name} {self.ratchet.name} {self.bit.name}"

    @property
    def sort_key(self) -> tuple[str, ...]:
        return tuple(normalize(p.name) for p in self.parts)


@dataclass
class Evidence:
    eligible: dict[tuple[int, int, int], list[dict]] = field(default_factory=dict)
    broader: dict[tuple[int, int, int], list[dict]] = field(default_factory=dict)
    eligible_events: int = 0
    broader_events: int = 0
    first_event: str | None = None
    last_event: str | None = None
    last_sync: str | None = None
    coverage: dict[str, int] = field(default_factory=dict)
