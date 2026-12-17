import random
from dataclasses import replace
from itertools import combinations

import pytest

from app.domain import assembly_ranking
from app.domain.assemblies import (
    ASSEMBLY_RULESET,
    AssemblyPart,
    Build,
    build_errors,
    candidate_builds,
    deck_errors,
)
from app.domain.large_search import search_candidates
from app.domain.models import Evidence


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


def test_different_metal_chips_can_coexist_and_combined_bits_omit_ratchets():
    builds = cx_builds()
    chips = [
        part(70, "lockChip", "Emperor", "modular", lock_chip_class="metal"),
        part(71, "lockChip", "Valkyrie", "modular", lock_chip_class="metal"),
        part(72, "lockChip", "Dran", "modular", lock_chip_class="standard"),
    ]
    builds = [
        Build(tuple(chips[i] if p.kind == "lockChip" else p for p in b.parts))
        for i, b in enumerate(builds)
    ]
    inventory = {p.id: 1 for b in builds for p in b.parts}
    assert not deck_errors(builds, inventory, ASSEMBLY_RULESET)
    combined = part(90, "bit", "Operate", "combined", combined=True)
    cx = Build(tuple(p for p in builds[0].parts if p.kind not in {"ratchet", "bit"}) + (combined,))
    assert not build_errors(cx, ASSEMBLY_RULESET)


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


@pytest.mark.parametrize("copies", [1, 2, 3])
@pytest.mark.parametrize("seed", range(5))
def test_shared_chip_search_matches_independent_exhaustive_decks(copies, seed):
    base = cx_builds()
    # Nine builds with shared chip, blade, assist, ratchet and bit conflicts.
    candidates = [
        Build(tuple(base[j].parts[-1] if p.kind == "bit" else p for p in b.parts))
        for b in base
        for j in range(3)
    ]
    inventory = {p.id: 1 for b in base for p in b.parts}
    inventory[30] = copies
    rng = random.Random(seed)
    evidence = Evidence(
        eligible={b.key: [{"event_id": n} for n in range(rng.randrange(4))] for b in candidates}
    )

    def score(b):
        n = len(evidence.eligible[b.key])
        return int(bool(n)), n

    ordered = sorted(candidates, key=lambda b: (-score(b)[0], -score(b)[1], b.sort_key))
    decks = [
        deck
        for deck in combinations(ordered, 3)
        if not deck_errors(list(deck), inventory, ASSEMBLY_RULESET)
    ]
    decks.sort(key=lambda d: (-sum(score(b)[0] for b in d), -sum(score(b)[1] for b in d)))
    result = search_candidates(
        candidates,
        inventory,
        evidence,
        ASSEMBLY_RULESET,
        preview=False,
        limit=3,
        max_nodes=200_000,
        warnings=[],
        validate=deck_errors,
    )
    assert [[tuple(c["part_ids"]) for c in d["combos"]] for d in result["lineups"]] == [
        [b.key for b in deck] for deck in decks[:3]
    ]


def test_assembly_candidate_limit_certificate_and_failure_are_exact(monkeypatch):
    builds = cx_builds()
    parts = list({p.id: p for b in builds for p in b.parts}.values())
    inventory = {p.id: 1 for p in parts}
    inventory[30] = 3
    evidence = Evidence(eligible={b.key: [{"event_id": 1}] for b in builds})
    expected = assembly_ranking.recommend_assemblies(
        parts, inventory, evidence, ASSEMBLY_RULESET, limit=1
    )
    monkeypatch.setattr(assembly_ranking, "MAX_CANDIDATES", 1)
    certified = assembly_ranking.recommend_assemblies(
        parts, inventory, evidence, ASSEMBLY_RULESET, limit=1
    )
    assert certified["lineups"] == expected["lineups"]
    assert certified["search_space"]["strategy"] == "certified_reported_assemblies"
    assert "candidate_count" not in certified  # The full space was not counted.
    failed = assembly_ranking.recommend_assemblies(
        parts, inventory, evidence, ASSEMBLY_RULESET, limit=3
    )
    assert failed["status"] == "search_limit"
    assert not failed["lineups"]
    inventory[30] = 1
    failed = assembly_ranking.recommend_assemblies(
        parts, inventory, evidence, ASSEMBLY_RULESET, limit=1
    )
    assert failed["status"] == "search_limit"
    assert not failed["lineups"]
