from dataclasses import replace
from itertools import combinations, product

import pytest

from app.domain.capacity import recommend_capacity
from app.domain.models import Combo, Evidence, Part, Ruleset
from app.domain.ranking import recommend
from app.domain.rules import lineup_errors


@pytest.fixture
def catalog():
    return [
        Part(group * 100 + i + 1, kind, f"{kind} {i:02}")
        for group, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(18)
    ]


def reported_diagonals(count):
    return Evidence(
        eligible={
            (i + 1, i + 101, i + 201): [{"event_id": 1}, {"event_id": 1}] for i in range(count)
        }
    )


def test_broad_search_preserves_ordered_top_three_and_deduplicated_support(catalog):
    quantities = {p.id: 1 for p in catalog}
    evidence = reported_diagonals(4)
    rules = Ruleset(verified=True)
    assert recommend(catalog, quantities, evidence, rules)["status"] == "search_limit"
    small = [p for p in catalog if p.id % 100 <= 4]
    expected = recommend(small, quantities, evidence, rules)
    result = recommend_capacity(list(reversed(catalog)), quantities, evidence, rules)
    assert result["status"] == "ok"
    assert result["lineups"] == expected["lineups"]
    assert result["candidate_count"] == 5832
    assert result["search_space"]["searched_candidates"] == 4
    assert all(deck["event_support"] == 3 for deck in result["lineups"])


@pytest.mark.parametrize("seed", range(3))
def test_certified_top_k_matches_independent_exhaustive_order(catalog, seed):
    small = [p for p in catalog if p.id % 100 <= 4]
    groups = [[p for p in small if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    candidates = [Combo(*items) for items in product(*groups)]
    evidence = reported_diagonals(4)
    for i, combo in enumerate(candidates):
        if (i + seed) % 5 == 0:
            evidence.eligible[combo.key] = [{"event_id": n} for n in range(1 + i % 4)]

    def support(combo):
        return len({row["event_id"] for row in evidence.eligible.get(combo.key, [])})

    candidates.sort(key=lambda c: (-bool(support(c)), -support(c), c.sort_key))
    quantities = {p.id: 1 for p in catalog}
    rules = Ruleset(verified=True)
    decks = [
        deck
        for deck in combinations(candidates, 3)
        if not lineup_errors(list(deck), quantities, rules)
    ]
    decks.sort(key=lambda deck: (-sum(bool(support(c)) for c in deck), -sum(map(support, deck))))
    result = recommend_capacity(catalog, quantities, evidence, rules)
    assert [[tuple(c["part_ids"]) for c in d["combos"]] for d in result["lineups"]] == [
        [c.key for c in deck] for deck in decks[:3]
    ]


@pytest.mark.parametrize("count", [0, 2, 3])
def test_sparse_evidence_uses_full_exact_search(catalog, count):
    quantities = {p.id: 1 for p in catalog}
    evidence = reported_diagonals(count)
    result = recommend_capacity(catalog, quantities, evidence, Ruleset(verified=True))
    assert result["status"] == "ok"
    assert result["search_space"]["strategy"] == "exact_full_candidates"
    assert [deck["reported_combos"] for deck in result["lineups"]] == (
        [3, 2, 2] if count == 3 else [count] * 3
    )
    small = [p for p in catalog if p.id % 100 <= 5]
    assert (
        result["lineups"]
        == recommend(small, quantities, evidence, Ruleset(verified=True))["lineups"]
    )
    if count == 3:
        assert (
            recommend_capacity(catalog, quantities, evidence, Ruleset(verified=True), limit=1)[
                "status"
            ]
            == "ok"
        )


def test_node_limit_and_ambiguous_name_ties_do_not_return_partial_certificate(catalog):
    quantities = {p.id: 1 for p in catalog}
    evidence = reported_diagonals(4)
    rules = Ruleset(verified=True)
    assert (
        recommend_capacity(catalog, quantities, evidence, rules, max_nodes=1)["status"]
        == "search_limit"
    )
    catalog[-1] = replace(catalog[-1], name=catalog[-2].name)
    assert recommend_capacity(catalog, quantities, evidence, rules)["status"] == "ok"


def test_full_search_cap_still_allows_exact_reported_certificate(catalog):
    quantities = {p.id: 1 for p in catalog}
    rules = Ruleset(verified=True)
    limited = recommend_capacity(catalog, quantities, Evidence(), rules, max_candidates=5000)
    assert limited["status"] == "search_limit"
    assert limited["lineups"] == []
    assert limited["candidate_count"] == 5832
    certified = recommend_capacity(
        catalog, quantities, reported_diagonals(4), rules, max_candidates=5000
    )
    assert certified["search_space"]["strategy"] == "certified_reported_candidates"
    assert (
        certified["lineups"]
        == recommend_capacity(catalog, quantities, reported_diagonals(4), rules)["lineups"]
    )


def test_inventory_rules_and_unsupported_build_filters_are_preserved(catalog):
    quantities = {p.id: 1 for p in catalog}
    evidence = reported_diagonals(4)
    assert recommend_capacity(catalog, quantities, evidence, Ruleset())["status"] == (
        "unsupported_ruleset"
    )
    assert (
        recommend_capacity(catalog, quantities, evidence, Ruleset(), preview=True)["status"]
        == "provisional"
    )
    catalog[0] = replace(catalog[0], configuration="integrated")
    quantities[2] = 0
    result = recommend_capacity(catalog, quantities, evidence, Ruleset(verified=True))
    assert result["status"] == "ok"
    assert any("integrated" in warning for warning in result["warnings"])


def test_small_inventory_uses_unchanged_optimizer(catalog):
    small = [p for p in catalog if p.id % 100 <= 4]
    quantities = {p.id: 1 for p in small}
    assert recommend_capacity(small, quantities, Evidence(), Ruleset(), preview=True) == recommend(
        small, quantities, Evidence(), Ruleset(), preview=True
    )
    with pytest.raises(ValueError, match="at least one"):
        recommend_capacity(small, quantities, Evidence(), Ruleset(), limit=0)
