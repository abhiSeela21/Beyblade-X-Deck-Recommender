from dataclasses import replace
from itertools import combinations, product

import pytest

from app.domain.inventory import read_inventory
from app.domain.models import RULESET, Combo, Evidence, Part, Ruleset
from app.domain.ranking import recommend, recommend_diverse
from app.domain.rules import lineup_errors


@pytest.mark.parametrize(
    ("first", "second", "same"),
    [
        ("KnightShield", "Knight Shield (Version 2.0)", True),
        ("TyrannoBeat", "T. Rex", True),
        ("Lightning L-Drago (Rapid-Hit Type)", "Lightning L-Drago (Upper Type)", True),
        ("SharkEdge", "Optimus Primal", False),
    ],
)
def test_wbo_deck_equivalence_keeps_catalog_ids_distinct(first, second, same):
    blade_a = Part(1, "blade", first)
    blade_b = Part(2, "blade", second)
    assert (blade_a.identity == blade_b.identity) is same
    assert blade_a.id != blade_b.id


def test_verified_profile_filters_banned_and_unmatched_parts(parts):
    catalog = [replace(part, catalog_available=True) for part in parts]
    catalog.extend(
        [
            Part(20, "bit", "MN", catalog_name="Metal Needle", catalog_available=True),
            Part(21, "blade", "Custom Blade"),
        ]
    )
    quantities = {part.id: 1 for part in catalog}
    result = recommend(catalog, quantities, Evidence(), RULESET)
    assert result["status"] == "ok"
    assert len(result["lineups"]) == 3
    assert result["candidate_count"] == 27
    assert any("banned" in warning for warning in result["warnings"])
    assert any("catalog match" in warning for warning in result["warnings"])


@pytest.fixture
def parts():
    return [
        Part(index * 3 + offset + 1, kind, f"{kind} {offset}")
        for index, kind in enumerate(("blade", "ratchet", "bit"))
        for offset in range(3)
    ]


def test_diverse_alternatives_match_constrained_exhaustive_search(parts):
    parts = [replace(p, catalog_available=True) for p in parts]
    quantities = {p.id: 1 for p in parts}
    groups = [[p for p in parts if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    candidates = [Combo(*items) for items in product(*groups)]
    evidence = Evidence(
        eligible={
            c.key: [{"event_id": n} for n in range(1 + i % 7)] for i, c in enumerate(candidates)
        }
    )
    result = recommend_diverse(parts, quantities, evidence, RULESET)
    assert (
        result["lineups"][0]
        == recommend(parts, quantities, evidence, RULESET, limit=1)["lineups"][0]
    )
    assert len(result["lineups"]) == 3
    prior = []
    valid = [
        deck
        for deck in combinations(candidates, 3)
        if not lineup_errors(list(deck), quantities, RULESET)
    ]
    for deck in result["lineups"]:
        keys = {tuple(c["part_ids"]) for c in deck["combos"]}
        feasible = [
            option
            for option in valid
            if all(len({c.key for c in option} & previous) <= 1 for previous in prior)
        ]
        assert deck["reported_combos"] == 3
        assert deck["event_support"] == max(
            sum(len(evidence.eligible[c.key]) for c in option) for option in feasible
        )
        prior.append(keys)
    assert result == recommend_diverse(parts, quantities, evidence, RULESET)


def test_diverse_alternatives_do_not_fill_with_unreported_combos(parts):
    parts = [replace(p, catalog_available=True) for p in parts]
    quantities = {p.id: 1 for p in parts}
    evidence = Evidence(
        eligible={tuple(parts[i * 3 + j].id for i in range(3)): [{"event_id": 1}] for j in range(3)}
    )
    assert len(recommend_diverse(parts, quantities, evidence, RULESET)["lineups"]) == 1
    assert len(recommend_diverse(parts, quantities, Evidence(), RULESET)["lineups"]) == 1


def test_inventory_bom_quantities_and_editorial_notes_are_not_evidence():
    rows = read_inventory(
        "\ufeffItem,Type,Status,Qty,Notes\r\n"
        'Example,Blade,Meta,2,"#1, 99%"\r\n'
        "Integrated,Blade (built-in ratchet),Meta,1,\r\n"
    )
    assert rows[0].quantity == 2
    assert rows[1].configuration == "integrated"
    assert set(rows[0].model_dump()) == {"name", "kind", "quantity", "configuration"}


@pytest.mark.parametrize(
    "csv",
    [
        "Item,Type,Qty\nX,Blade,-1",
        "Item,Type,Qty\nX,Blade,1.5",
        "Item,Type,Qty\nX,Blade,100",
        "Item,Type,Qty\nX,Unknown,1",
        "Item,Type,Qty\nX,Blade,1\nx,Blade,1",
        "Item,Qty\nX,1",
        "Item,Type,Qty\n",
    ],
)
def test_invalid_csv_does_not_silently_change_inventory(csv):
    with pytest.raises(ValueError):
        read_inventory(csv)


def test_unverified_rules_never_issue_legality(parts):
    quantities = {p.id: 1 for p in parts}
    blocked = recommend(parts, quantities, Evidence(), Ruleset())
    assert blocked["status"] == "unsupported_ruleset"
    preview = recommend(parts, quantities, Evidence(), Ruleset(), preview=True)
    assert preview["status"] == "provisional"
    assert preview["rules_verified"] is False
    assert len(preview["lineups"]) == 3


def test_missing_report_does_not_prevent_building(parts):
    result = recommend(parts, {p.id: 1 for p in parts}, Evidence(), Ruleset(), preview=True)
    assert result["candidate_count"] == 27
    assert result["lineups"][0]["reported_combos"] == 0
    assert all(
        c["evidence_status"] == "unreported_in_scope" for c in result["lineups"][0]["combos"]
    )


def test_exact_optimizer_matches_independent_exhaustive_search(parts):
    combos = [Combo(*group) for group in product(parts[:3], parts[3:6], parts[6:])]
    evidence = Evidence()
    for index, combo in enumerate(combos):
        if index % 4 == 0:
            evidence.eligible[combo.key] = [{"event_id": n} for n in range(index % 7 + 1)]
    quantities = {p.id: 1 for p in parts}
    rules = Ruleset(verified=True)
    expected = []
    for lineup in combinations(combos, 3):
        if not lineup_errors(list(lineup), quantities, rules):
            supports = [len(evidence.eligible.get(combo.key, [])) for combo in lineup]
            expected.append((sum(bool(n) for n in supports), sum(supports)))
    result = recommend(parts, quantities, evidence, rules)
    actual = [(row["reported_combos"], row["event_support"]) for row in result["lineups"]]
    assert actual == sorted(expected, reverse=True)[:3]


def test_experimental_score_matches_exhaustive_search_and_preserves_raw_counts(parts):
    quantities = {part.id: 1 for part in parts}
    rules = Ruleset(verified=True)
    candidates = [Combo(*items) for items in product(parts[:3], parts[3:6], parts[6:])]

    def score(combo):
        return (combo.blade.id * combo.ratchet.id + combo.bit.id) % 7, combo.bit.id

    expected = max(
        tuple(sum(score(combo)[index] for combo in lineup) for index in (0, 1))
        for lineup in combinations(candidates, 3)
        if not lineup_errors(list(lineup), quantities, rules)
    )
    result = recommend(parts, quantities, Evidence(), rules, score_combo=score, limit=1)
    keys = {tuple(combo["part_ids"]) for combo in result["lineups"][0]["combos"]}
    actual = tuple(
        sum(score(combo)[index] for combo in candidates if combo.key in keys) for index in (0, 1)
    )
    assert actual == expected
    assert result["lineups"][0]["reported_combos"] == 0
    assert result["lineups"][0]["event_support"] == 0


def test_duplicate_event_rows_do_not_inflate_support(parts):
    evidence = Evidence(eligible={(1, 4, 7): [{"event_id": 1}, {"event_id": 1}]})
    result = recommend(parts, {p.id: 1 for p in parts}, evidence, Ruleset(), preview=True)
    assert result["lineups"][0]["event_support"] == 1


def test_more_reported_combos_beat_one_popular_combo(parts):
    evidence = Evidence(
        eligible={
            (1, 4, 7): [{"event_id": i} for i in range(100)],
            (1, 5, 8): [{"event_id": 1}],
            (2, 6, 9): [{"event_id": 1}],
            (3, 4, 7): [{"event_id": 1}],
        }
    )
    result = recommend(parts, {p.id: 1 for p in parts}, evidence, Ruleset(), preview=True)
    assert result["lineups"][0]["reported_combos"] == 3
    assert result["lineups"][0]["event_support"] == 3


def test_quantities_do_not_override_duplicate_restrictions(parts):
    combo = Combo(parts[0], parts[3], parts[6])
    errors = lineup_errors([combo] * 3, {p.id: 3 for p in parts}, Ruleset(), preview=True)
    assert any("repeating" in error for error in errors)


def test_duplicate_identity_aliases_are_not_distinct_parts(parts):
    parts[0] = Part(1, "blade", "Original", duplicate_group="same-blade")
    parts[1] = Part(2, "blade", "Version 2", duplicate_group="same-blade")
    result = recommend(parts, {p.id: 1 for p in parts}, Evidence(), Ruleset(), preview=True)
    assert result["status"] == "insufficient_inventory"


def test_integrated_and_combined_configs_are_excluded(parts):
    parts.append(Part(10, "blade", "Integrated", "integrated"))
    parts.append(Part(11, "bit", "Combined", "combined"))
    result = recommend(parts, {p.id: 1 for p in parts}, Evidence(), Ruleset(), preview=True)
    assert len(result["warnings"]) == 2
    assert result["candidate_count"] == 27


def test_insufficient_inventory_is_distinct_from_sparse_evidence(parts):
    result = recommend(
        parts, {p.id: 1 for p in parts if p.id != 1}, Evidence(), Ruleset(), preview=True
    )
    assert result["status"] == "insufficient_inventory"
    assert "blades" in result["message"]


def test_stable_ties_and_explicit_search_limit(parts):
    quantities = {p.id: 1 for p in parts}
    first = recommend(parts, quantities, Evidence(), Ruleset(), preview=True)
    second = recommend(list(reversed(parts)), quantities, Evidence(), Ruleset(), preview=True)
    assert first["lineups"] == second["lineups"]
    limited = recommend(parts, quantities, Evidence(), Ruleset(), preview=True, max_nodes=1)
    assert limited["status"] == "search_limit"
    assert limited["lineups"] == []
