from dataclasses import replace

from app.domain.assemblies import (
    ASSEMBLY_RULESET,
    AssemblyPart,
    Build,
    build_errors,
    candidate_builds,
    deck_errors,
)


def part(pid, kind, name, configuration="conventional", **metadata):
    return AssemblyPart(pid, kind, name, configuration, catalog_available=True, **metadata)


def test_integrated_builds_have_two_owned_parts_and_no_fabricated_ratchet():
    blade = part(1, "blade", "BulletGriffon", "integrated", ratchet_integrated=True)
    bit = part(2, "bit", "Ball")
    ratchet = part(3, "ratchet", "9-60")
    combined = part(4, "bit", "Operate", "combined", combined=True)
    assert not build_errors(Build((blade, bit)), ASSEMBLY_RULESET)
    assert build_errors(Build((blade, ratchet, bit)), ASSEMBLY_RULESET)
    assert build_errors(Build((blade, combined)), ASSEMBLY_RULESET)
    normal = part(5, "blade", "WizardRod")
    assert not build_errors(Build((normal, combined)), ASSEMBLY_RULESET)
    builds = list(
        candidate_builds(
            [blade, bit, ratchet, combined], {1: 1, 2: 1, 3: 1, 4: 1}, ASSEMBLY_RULESET
        )
    )
    assert [b.key for b in builds] == [(1, 2)]


def cx_builds():
    chip = part(30, "lockChip", "Dran", "modular", lock_chip_class="standard")
    return [
        Build(
            (
                part(i, "blade", f"Main{i}", "modular", system="CX"),
                chip,
                part(i + 10, "assistBlade", f"Assist{i}", "modular"),
                part(i + 40, "ratchet", f"Ratchet{i}"),
                part(i + 50, "bit", f"Bit{i}"),
            )
        )
        for i in range(1, 4)
    ]


def test_basic_chip_repetition_consumes_copies_and_metal_chips_are_unique():
    builds = cx_builds()
    inventory = {p.id: 1 for b in builds for p in b.parts}
    assert deck_errors(builds, inventory, ASSEMBLY_RULESET)
    inventory[30] = 3
    assert not deck_errors(builds, inventory, ASSEMBLY_RULESET)
    metal = part(30, "lockChip", "Valkyrie", "modular", lock_chip_class="metal")
    metal_builds = [
        Build(tuple(metal if p.kind == "lockChip" else p for p in b.parts)) for b in builds
    ]
    assert any("repeating" in e for e in deck_errors(metal_builds, inventory, ASSEMBLY_RULESET))


def test_cxe_requires_overblade_and_cx_rejects_extra_components():
    build = cx_builds()[0]
    over = part(90, "overBlade", "Break", "modular")
    assert build_errors(Build((*build.parts, over)), ASSEMBLY_RULESET)
    expand = Build(tuple(replace(p, system="CXE") if p.kind == "blade" else p for p in build.parts))
    assert build_errors(expand, ASSEMBLY_RULESET)
    assert not build_errors(Build((*expand.parts, over)), ASSEMBLY_RULESET)


def test_gravity_eclipse_and_missing_metadata_are_rejected():
    build = cx_builds()[0]
    invalid = Build(
        tuple(
            replace(p, name="Eclipse")
            if p.kind == "blade"
            else replace(p, name="Gravity")
            if p.kind == "assistBlade"
            else p
            for p in build.parts
        )
    )
    assert any("Gravity" in error for error in build_errors(invalid, ASSEMBLY_RULESET))
    missing = Build(
        tuple(replace(p, lock_chip_class="") if p.kind == "lockChip" else p for p in build.parts)
    )
    assert build_errors(missing, ASSEMBLY_RULESET)
