import random
from dataclasses import replace
from itertools import combinations, product

import pytest

from app.domain.large_search import search_large
from app.domain.models import Combo, Evidence, Part, Ruleset
from app.domain.rules import lineup_errors


@pytest.mark.parametrize("seed", range(15))
def test_full_search_matches_independent_ordered_enumeration(seed):
    rng = random.Random(seed)
    parts = [
        Part(g * 10 + i, kind, f"{kind} {i}")
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(4)
    ]
    # Include physical aliases and identical normalized-name ties in some trials.
    if seed % 3 == 0:
        parts[0] = replace(parts[0], duplicate_group="alias")
        parts[1] = replace(parts[1], duplicate_group="alias")
    if seed % 4 == 0:
        parts[2] = replace(parts[2], name=parts[3].name)
    rng.shuffle(parts)
    quantities = {p.id: 1 for p in parts}
    groups = [[p for p in parts if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    combos = [Combo(*items) for items in product(*groups)]
    supports = {c.key: rng.randrange(4) if rng.random() < 0.25 else 0 for c in combos}
    evidence = Evidence(
        eligible={
            key: [{"event_id": n} for n in range(count)] * 2
            for key, count in supports.items()
            if count
        }
    )
    combos.sort(key=lambda c: (-bool(supports[c.key]), -supports[c.key], c.sort_key))
    rules = Ruleset(verified=True)
    decks = [
        deck for deck in combinations(combos, 3) if not lineup_errors(list(deck), quantities, rules)
    ]
    decks.sort(
        key=lambda deck: (
            -sum(bool(supports[c.key]) for c in deck),
            -sum(supports[c.key] for c in deck),
        )
    )
    result = search_large(
        parts, quantities, evidence, rules, preview=False, limit=3, max_nodes=200_000
    )
    assert result["status"] == ("ok" if decks else "insufficient_inventory")
    assert [[tuple(c["part_ids"]) for c in d["combos"]] for d in result["lineups"]] == [
        [c.key for c in deck] for deck in decks[:3]
    ]


def test_capacity_and_work_limits_never_return_partial_results():
    parts = [
        Part(g * 100 + i, kind, f"{kind} {i}")
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(64)
    ]
    quantities = {p.id: 1 for p in parts}
    options = dict(preview=False, limit=3, max_nodes=200_000)
    result = search_large(parts, quantities, Evidence(), Ruleset(verified=True), **options)
    assert result["status"] == "search_limit"
    assert not result["lineups"]
    small = [p for p in parts if p.id % 100 < 4]
    result = search_large(
        small, quantities, Evidence(), Ruleset(verified=True), **{**options, "max_nodes": 10}
    )
    assert result["status"] == "search_limit"
    assert not result["lineups"]
