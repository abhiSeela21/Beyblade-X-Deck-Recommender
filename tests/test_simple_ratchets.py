from dataclasses import replace

import pytest

from app.domain.assemblies import (
    ASSEMBLY_RULESET,
    AssemblyPart,
    Build,
    build_errors,
    candidate_builds,
    part_issue,
)


def part(pid, kind, name, configuration="conventional", **metadata):
    return AssemblyPart(pid, kind, name, configuration, catalog_available=True, **metadata)


@pytest.mark.parametrize("name", ["3-85", "4-55", "7-55", "9-65", "M-85"])
def test_simple_only_blade_requires_explicit_simple_metadata(name):
    clock = part(
        1,
        "blade",
        "ClockMirage",
        "simple_only",
        simple_ratchets_only=True,
        ratchet_integrated=False,
    )
    simple = part(2, "ratchet", name, "simple", simple=True)
    bit = part(3, "bit", "Ball")
    assert not build_errors(Build((clock, simple, bit)), ASSEMBLY_RULESET)
    for wrong in (
        replace(simple, configuration="conventional", simple=False),
        replace(simple, simple=None),
    ):
        assert build_errors(Build((clock, wrong, bit)), ASSEMBLY_RULESET)
    for name in ("Operate", "Turbo"):
        combined = part(4, "bit", name, "combined", combined=True)
        assert build_errors(Build((clock, combined)), ASSEMBLY_RULESET)
    assert part_issue(replace(clock, simple_ratchets_only=None), ASSEMBLY_RULESET)


@pytest.mark.parametrize("system", ["CX", "CXE"])
def test_simple_ratchets_also_fit_ordinary_and_cx_blades_without_name_inference(system):
    normal = part(1, "blade", "SilverWolf")
    simple = part(2, "ratchet", "An explicitly classified part", "simple", simple=True)
    bit = part(3, "bit", "Ball")
    assert not build_errors(Build((normal, simple, bit)), ASSEMBLY_RULESET)
    cx = part(4, "blade", "Arc", "modular", system=system)
    chip = part(5, "lockChip", "Wizard", "modular", lock_chip_class="standard")
    assist = part(6, "assistBlade", "Round", "modular")
    over = (part(7, "overBlade", "Flow", "modular"),) if system == "CXE" else ()
    assert not build_errors(Build((cx, chip, assist, simple, bit, *over)), ASSEMBLY_RULESET)


def test_generator_never_emits_incompatible_simple_only_builds():
    parts = [
        part(
            1,
            "blade",
            "ClockMirage",
            "simple_only",
            simple_ratchets_only=True,
            ratchet_integrated=False,
        ),
        part(2, "ratchet", "9-65", "simple", simple=True),
        part(3, "ratchet", "9-60", simple=False),
        part(4, "bit", "Ball"),
        part(5, "bit", "Operate", "combined", combined=True),
    ]
    inventory = {p.id: 1 for p in parts}
    assert [b.key for b in candidate_builds(parts, inventory, ASSEMBLY_RULESET)] == [(1, 2, 4)]
    inventory[2] = 0
    assert not list(candidate_builds(parts, inventory, ASSEMBLY_RULESET))
