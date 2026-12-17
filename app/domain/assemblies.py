"""Physical assembly contracts for the application; frozen Combo rules stay separate."""

from collections import Counter
from dataclasses import dataclass, replace
from itertools import product

from app.domain.models import DRAFT_RULESET, RULESET, Part, Ruleset, normalize

ROLES = ("blade", "lockChip", "overBlade", "assistBlade", "ratchet", "bit")
ASSEMBLY_RULESET = replace(
    RULESET,
    id="wbo-x-3on3-assemblies-2026-12-17",
    name="WBO X 3on3 base rules · conventional, integrated, CX and Simple parts",
    reviewed_on="2026-12-17",
    note="Checks catalog-backed assembly and base deck composition. Physical condition, "
    "authenticity and optional event rules still require the event judge.",
)
ASSEMBLY_DRAFT_RULESET = replace(
    DRAFT_RULESET,
    id="wbo-x-assembly-draft-1",
    name="WBO X 3on3 · assembly preview (draft)",
    note="Preview checks supported assemblies and owned quantities. "
    "It is not a WBO legality certification.",
)


@dataclass(frozen=True)
class AssemblyPart(Part):
    system: str = ""
    lock_chip_class: str = ""
    ratchet_integrated: bool | None = None
    combined: bool | None = None
    simple: bool | None = None
    simple_ratchets_only: bool | None = None


def part_issue(part: Part, rules: Ruleset) -> str | None:
    name = normalize(part.catalog_name or part.name)
    if f"{part.kind}:{name}" in rules.banned_parts:
        return f"{part.name} is banned under the base rules."
    if rules.requires_catalog and not part.catalog_available:
        return f"{part.name}: an available WBO catalog match is required."
    supported = part.configuration == "conventional" and part.kind in {"blade", "ratchet", "bit"}
    if isinstance(part, AssemblyPart):
        supported |= (
            part.kind == "ratchet" and part.configuration == "simple" and part.simple is True
        )
        supported |= (
            part.kind == "blade"
            and part.configuration == "simple_only"
            and part.simple_ratchets_only is True
            and part.ratchet_integrated is False
        )
        supported |= part.kind == "blade" and (
            part.configuration == "integrated"
            and part.ratchet_integrated is True
            or part.configuration == "modular"
            and part.system in {"CX", "CXE"}
        )
        supported |= (
            part.kind == "bit" and part.configuration == "combined" and part.combined is True
        )
        supported |= part.kind in {"overBlade", "assistBlade"} and part.configuration == "modular"
        supported |= (
            part.kind == "lockChip"
            and part.configuration == "modular"
            and part.lock_chip_class in {"standard", "metal"}
        )
    if not supported:
        return f"{part.name}: assembly metadata is unsupported or incomplete."
    return None


@dataclass(frozen=True)
class Build:
    parts: tuple[Part, ...]

    def __post_init__(self):
        if any(p.kind not in ROLES for p in self.parts):
            raise ValueError("Unknown component role.")
        if len({p.kind for p in self.parts}) != len(self.parts):
            raise ValueError("Each build role may appear only once.")
        object.__setattr__(
            self, "parts", tuple(sorted(self.parts, key=lambda p: ROLES.index(p.kind)))
        )

    @property
    def key(self):
        return tuple(p.id for p in self.parts)

    @property
    def sort_key(self):
        return tuple(normalize(p.name) for p in self.parts)

    @property
    def label(self):
        return " ".join(p.name for p in self.parts)

    @property
    def exclusive_identities(self):
        return frozenset(
            p.identity
            for p in self.parts
            if not (
                isinstance(p, AssemblyPart)
                and p.kind == "lockChip"
                and p.lock_chip_class == "standard"
            )
        )

    @property
    def components(self):
        return [{"role": p.kind, "part_id": p.id, "name": p.name} for p in self.parts]


def build_errors(build: Build, rules: Ruleset) -> list[str]:
    errors = [issue for p in build.parts if (issue := part_issue(p, rules))]
    by_role = {p.kind: p for p in build.parts}
    blade, bit = by_role.get("blade"), by_role.get("bit")
    if blade is None or bit is None:
        return [*errors, "A complete build needs a blade and a bit."]
    expected = {"blade", "bit"}
    system = getattr(blade, "system", "")
    if blade.configuration == "modular":
        expected |= {"lockChip", "assistBlade"}
        if system == "CXE":
            expected.add("overBlade")
    integrated_blade = blade.configuration == "integrated"
    integrated_bit = bit.configuration == "combined"
    if getattr(blade, "simple_ratchets_only", None) is True:
        ratchet = by_role.get("ratchet")
        if integrated_bit or ratchet is None or getattr(ratchet, "simple", None) is not True:
            errors.append(
                "This blade requires a separate, catalog-confirmed Simple ratchet "
                "and an ordinary bit; standard ratchets and combined bits do not fit."
            )
    if integrated_blade and integrated_bit:
        errors.append("A ratchet-integrated blade cannot use a combined ratchet/bit.")
    if not integrated_blade and not integrated_bit:
        expected.add("ratchet")
    if set(by_role) != expected:
        errors.append(
            "Build components do not match the required assembly; do not add a ratchet "
            "to integrated parts or omit CX components."
        )
    assist = by_role.get("assistBlade")
    if (
        assist
        and normalize(assist.catalog_name or assist.name) == "gravity"
        and (normalize(blade.catalog_name or blade.name) == "eclipse")
    ):
        errors.append("Gravity cannot be used with Eclipse.")
    return errors


def deck_errors(
    builds: list[Build], inventory: dict[int, int], rules: Ruleset, *, preview: bool = False
) -> list[str]:
    errors = []
    if not rules.verified and not preview:
        errors.append("Ruleset verification is pending; no legality result is available.")
    if len(builds) != 3:
        errors.append("A lineup must contain exactly three Beys.")
    used, identities = Counter(), Counter()
    for build in builds:
        errors.extend(build_errors(build, rules))
        used.update(p.id for p in build.parts)
        identities.update(
            p.identity
            for p in build.parts
            if not (
                isinstance(p, AssemblyPart)
                and p.kind == "lockChip"
                and p.lock_chip_class == "standard"
            )
        )
    if any(n > 1 for n in identities.values()):
        errors.append("This profile forbids repeating parts except basic lock chips.")
    if any(n > inventory.get(pid, 0) for pid, n in used.items()):
        errors.append("The lineup uses more parts than the inventory contains.")
    return errors


def candidate_builds(parts: list[Part], quantities: dict[int, int], rules: Ruleset):
    """Yield complete physical builds; never turn a complete CX name into spare parts."""
    groups = {
        kind: [
            p
            for p in parts
            if p.kind == kind and quantities.get(p.id, 0) > 0 and not part_issue(p, rules)
        ]
        for kind in ROLES
    }
    bits = [p for p in groups["bit"] if p.configuration == "conventional"]
    combined = [p for p in groups["bit"] if p.configuration == "combined"]
    for blade in groups["blade"]:
        if blade.configuration == "integrated" and not bits:
            continue
        if blade.configuration != "integrated" and not (groups["ratchet"] and bits or combined):
            continue
        head_groups = [[blade]]
        if blade.configuration == "modular":
            head_groups.append(groups["lockChip"])
            if getattr(blade, "system", "") == "CXE":
                head_groups.append(groups["overBlade"])
            head_groups.append(groups["assistBlade"])
        for head in product(*head_groups):
            tails = (
                ((bit,) for bit in bits)
                if blade.configuration == "integrated"
                else (
                    tail
                    for group in (product(groups["ratchet"], bits), ((bit,) for bit in combined))
                    for tail in group
                )
            )
            for tail in tails:
                build = Build((*head, *tail))
                if not build_errors(build, rules):
                    yield build
