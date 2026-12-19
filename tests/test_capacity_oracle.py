"""Property/randomized oracle tests for recommend_capacity and certified search."""

import random
from itertools import product

import pytest

from app.domain.capacity import recommend_capacity
from app.domain.large_search import search_large
from app.domain.models import Evidence, Part, Ruleset, normalize
from app.domain.ranking import recommend
from app.domain.rules import supported_inventory

SEEDS = range(200)


def _deck_signature(result: dict) -> list[tuple[list[list[int]], int, int]]:
    return [
        (
            [list(combo["part_ids"]) for combo in deck["combos"]],
            deck["reported_combos"],
            deck["event_support"],
        )
        for deck in result["lineups"]
    ]


def _generate_case(seed: int) -> tuple[list[Part], dict[int, int], Evidence, Ruleset, bool, dict]:
    rng = random.Random(seed)
    parts: list[Part] = []
    quantities: dict[int, int] = {}
    next_id = 1

    # Choose ruleset and preview mode.
    mode = seed % 6
    if mode == 0:
        rules = Ruleset(verified=False, requires_catalog=False)
        preview = False
    elif mode == 1:
        rules = Ruleset(verified=False, requires_catalog=False)
        preview = True
    elif mode in (2, 3):
        rules = Ruleset(
            verified=True,
            requires_catalog=True,
            banned_parts=("bit:metalneedle", "bit:mn"),
        )
        preview = False
    else:
        rules = Ruleset(verified=True, requires_catalog=False)
        preview = False

    allow_duplicate_names = (seed % 7) == 0
    allow_duplicate_identity = (seed % 4) == 0

    for kind in ("blade", "ratchet", "bit"):
        count = rng.randint(3, 6)
        for idx in range(count):
            pid = next_id
            next_id += 1
            if allow_duplicate_names and idx == count - 1 and count >= 4:
                name = f"{kind} {idx - 1:02d}"
            else:
                name = f"{kind} {idx:02d}"

            dup_group = ""
            if allow_duplicate_identity and idx == count - 1 and count >= 4:
                dup_group = f"{kind}:shared_id"
            elif allow_duplicate_identity and idx == count - 2 and count >= 4:
                dup_group = f"{kind}:shared_id"

            catalog_available = rng.random() > 0.12
            parts.append(
                Part(
                    id=pid,
                    kind=kind,
                    name=name,
                    configuration="conventional",
                    duplicate_group=dup_group,
                    catalog_available=catalog_available,
                )
            )
            quantities[pid] = rng.choices([0, 1, 2, 3], weights=[1, 4, 3, 2])[0]

    # Occasionally inject integrated, banned, or catalog-unavailable parts.
    if seed % 3 == 0:
        pid = next_id
        next_id += 1
        parts.append(
            Part(
                id=pid,
                kind="blade",
                name=f"integrated blade {pid}",
                configuration="integrated",
                catalog_available=True,
            )
        )
        quantities[pid] = rng.choice([1, 2])

    if seed % 5 == 0:
        pid = next_id
        next_id += 1
        parts.append(
            Part(
                id=pid,
                kind="bit",
                name="Metal Needle",
                configuration="conventional",
                catalog_available=True,
            )
        )
        quantities[pid] = rng.choice([1, 2])

    rng.shuffle(parts)

    blades = [p for p in parts if p.kind == "blade"]
    ratchets = [p for p in parts if p.kind == "ratchet"]
    bits = [p for p in parts if p.kind == "bit"]
    all_combos = list(product(blades, ratchets, bits))
    rng.shuffle(all_combos)

    # Cover 0, 1, 2, 3, and 4+ reported combos, with ties and shared parts.
    evidence_bucket = seed % 5
    if evidence_bucket == 0:
        num_reported = 0
    elif evidence_bucket == 1:
        num_reported = rng.choice([1, 2])
    elif evidence_bucket == 2:
        num_reported = 3
    elif evidence_bucket == 3:
        num_reported = rng.randint(4, min(8, len(all_combos)))
    else:
        num_reported = rng.randint(min(12, len(all_combos)), min(28, len(all_combos)))

    eligible: dict[tuple[int, int, int], list[dict]] = {}
    for combo in all_combos[:num_reported]:
        key = (combo[0].id, combo[1].id, combo[2].id)
        # Deliberately keep support values small (1..3) to produce tied scores.
        support_count = rng.choice([1, 1, 2, 3])
        rows = [{"event_id": eid} for eid in range(1, support_count + 1)]
        if rng.random() < 0.3:
            # Duplicate event_id to verify distinct-event deduplication.
            rows.append({"event_id": 1})
        eligible[key] = rows

    evidence = Evidence(eligible=eligible)
    meta = {
        "num_reported": num_reported,
        "has_integrated": any(p.configuration == "integrated" for p in parts),
        "has_banned": any(normalize(p.name) == "metalneedle" for p in parts),
        "has_dup_identity": allow_duplicate_identity,
        "has_dup_names": allow_duplicate_names,
    }
    return parts, quantities, evidence, rules, preview, meta


@pytest.mark.parametrize("seed", SEEDS)
def test_capacity_oracle_matches_exhaustive_recommend(seed: int):
    parts, quantities, evidence, rules, preview, _ = _generate_case(seed)
    expected = recommend(parts, quantities, evidence, rules, preview=preview, limit=3)
    actual = recommend_capacity(parts, quantities, evidence, rules, preview=preview, limit=3)

    assert actual["status"] == expected["status"], f"seed={seed} status mismatch"
    assert _deck_signature(actual) == _deck_signature(expected), f"seed={seed} lineup mismatch"
    assert actual["lineups"] == expected["lineups"], f"seed={seed} full lineup payload mismatch"

    # Also verify the certified_reported_candidates and search_large paths directly.
    if not rules.verified and not preview:
        return

    usable, _ = supported_inventory(parts, quantities, rules)
    groups = [[p for p in usable if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    if any(len({p.identity for p in group}) < 3 for group in groups):
        return

    unique_names = all(len({normalize(p.name) for p in group}) == len(group) for group in groups)
    reported = {key for key, rows in evidence.eligible.items() if rows}
    restricted = recommend(
        parts,
        quantities,
        evidence,
        rules,
        preview=preview,
        limit=3,
        allowed_keys=reported,
    )

    if (
        unique_names
        and restricted["status"] in {"ok", "provisional"}
        and len(restricted["lineups"]) == 3
    ):
        assert restricted["status"] == expected["status"], f"seed={seed} certified status mismatch"
        assert _deck_signature(restricted) == _deck_signature(expected), (
            f"seed={seed} certified lineup mismatch"
        )
        assert restricted["lineups"] == expected["lineups"]
    else:
        fallback = search_large(
            parts,
            quantities,
            evidence,
            rules,
            preview=preview,
            limit=3,
            max_nodes=200_000,
        )
        assert fallback["status"] == expected["status"], f"seed={seed} fallback status mismatch"
        assert _deck_signature(fallback) == _deck_signature(expected), (
            f"seed={seed} fallback lineup mismatch"
        )
        assert fallback["lineups"] == expected["lineups"]


def test_oracle_generator_covers_all_required_edge_cases():
    certified_count = 0
    fallback_count = 0
    reported_buckets = set()
    seen_statuses = set()
    seen_ties = False
    seen_shared_parts = False
    seen_quantities = set()

    for seed in SEEDS:
        parts, quantities, evidence, rules, preview, meta = _generate_case(seed)
        seen_quantities.update(quantities.values())
        if meta["num_reported"] in (0, 1, 2, 3):
            reported_buckets.add(meta["num_reported"])
        elif meta["num_reported"] >= 4:
            reported_buckets.add("4+")

        supports = [len({r["event_id"] for r in rows}) for rows in evidence.eligible.values()]
        if len(supports) != len(set(supports)):
            seen_ties = True
        keys = list(evidence.eligible.keys())
        if len(keys) >= 2:
            for i in range(len(keys)):
                for j in range(i + 1, len(keys)):
                    if set(keys[i]) & set(keys[j]):
                        seen_shared_parts = True
                        break

        res = recommend(parts, quantities, evidence, rules, preview=preview, limit=3)
        seen_statuses.add(res["status"])

        usable, _ = supported_inventory(parts, quantities, rules)
        groups = [[p for p in usable if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
        if (rules.verified or preview) and all(len({p.identity for p in g}) >= 3 for g in groups):
            unique_names = all(len({normalize(p.name) for p in g}) == len(g) for g in groups)
            reported = {k for k, rows in evidence.eligible.items() if rows}
            restricted = recommend(
                parts, quantities, evidence, rules, preview=preview, limit=3, allowed_keys=reported
            )
            if (
                unique_names
                and restricted["status"] in {"ok", "provisional"}
                and len(restricted["lineups"]) == 3
            ):
                certified_count += 1
            else:
                fallback_count += 1

    assert certified_count > 10
    assert fallback_count > 10
    assert reported_buckets == {0, 1, 2, 3, "4+"}
    expected_statuses = {"ok", "provisional", "unsupported_ruleset", "insufficient_inventory"}
    assert expected_statuses.issubset(seen_statuses)
    assert seen_ties
    assert seen_shared_parts
    assert {0, 1, 2, 3}.issubset(seen_quantities)
