from datetime import date

import pytest

from app.domain.evaluation import evaluate_holdout, evaluate_organizers
from app.domain.models import Evidence, Part


def test_alternative_comparison_scores_union_once_and_preserves_first_choice():
    from itertools import product

    parts = [
        Part(g * 3 + n, kind, f"{kind} {n}", catalog_available=True)
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for n in range(1, 4)
    ]
    groups = [[p.id for p in parts if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    early = {"event_id": 1, "wbo_event_id": 101, "date": "2026-12-01T00:00:00Z"}
    later = {"event_id": 2, "wbo_event_id": 102, "date": "2026-12-13T00:00:00Z"}
    evidence = Evidence(eligible={key: [early, later, later] for key in product(*groups)})
    result = evaluate_holdout(
        parts,
        {p.id: 1 for p in parts},
        evidence,
        cutoff=date(2026, 12, 12),
        compare_alternatives=True,
        random_trials=2,
    )
    comparison = result["alternative_comparison"]
    for method in comparison.values():
        assert method["lineup_count"] == 3
        assert method["per_lineup"][0] == result["ranking"]
        assert method["union"]["holdout_reported_combos"] == method["distinct_combos_offered"]
        assert method["union"]["holdout_combo_event_support"] == method["distinct_combos_offered"]
    assert comparison["diverse"]["distinct_combos_offered"] >= 6


def test_holdout_uses_utc_dates_and_ranks_before_scoring_later_reports():
    parts = [
        Part(group * 3 + index, kind, f"{kind} {index}", catalog_available=True)
        for group, kind in enumerate(("blade", "ratchet", "bit"))
        for index in range(1, 4)
    ]
    early = {"event_id": 1, "wbo_event_id": 101, "date": "2026-12-11T23:59:00+00:00"}
    at_cutoff = {"event_id": 2, "wbo_event_id": 102, "date": "2026-12-11T18:00:00-06:00"}
    later = {"event_id": 3, "wbo_event_id": 103, "date": "2026-12-13T00:00:00+00:00"}
    after_end = {"event_id": 4, "wbo_event_id": 104, "date": "2026-12-14T00:00:00+00:00"}
    evidence = Evidence(
        eligible={
            (1, 5, 8): [early, at_cutoff, at_cutoff],
            (2, 6, 9): [early, at_cutoff, later],
            (3, 4, 7): [early, after_end],
            (1, 4, 7): [at_cutoff, later],
            (2, 5, 8): [at_cutoff, later],
            (3, 6, 9): [at_cutoff, later],
            (10, 4, 7): [later],
        },
        broader={(3, 4, 7): [at_cutoff]},
    )

    result = evaluate_holdout(
        parts,
        {part.id: 1 for part in parts},
        evidence,
        cutoff=date(2026, 12, 12),
        through=date(2026, 12, 13),
    )

    assert result["training_events"] == [{"wbo_event_id": 101, "date_utc": "2026-12-11"}]
    assert result["holdout_events"] == [
        {"wbo_event_id": 102, "date_utc": "2026-12-12"},
        {"wbo_event_id": 103, "date_utc": "2026-12-13"},
    ]
    assert result["holdout_distinct_combos"] == 6
    assert result["holdout_combos_buildable_from_inventory"] == 5
    assert result["ranking"] == {
        "training_reported_combos": 3,
        "training_combo_event_support": 3,
        "holdout_reported_combos": 2,
        "holdout_combo_event_support": 3,
        "holdout_events_with_a_hit": 2,
    }
    assert result["no_evidence_baseline"] == {
        "training_reported_combos": 0,
        "training_combo_event_support": 0,
        "holdout_reported_combos": 3,
        "holdout_combo_event_support": 6,
        "holdout_events_with_a_hit": 2,
    }
    assert result["part_popularity_baseline"] == result["no_evidence_baseline"]
    assert result["random_baseline"]["trials"] == 500
    assert 0 < result["random_baseline"]["mean"]["holdout_reported_combos"] < 3


def test_baselines_deduplicate_events_and_ignore_future_popularity():
    parts = [
        Part(group * 4 + index, kind, f"{kind} {index}", catalog_available=True)
        for group, kind in enumerate(("blade", "ratchet", "bit"))
        for index in range(1, 5)
    ]
    early = {"event_id": 1, "wbo_event_id": 101, "date": "2026-12-01T00:00:00Z"}
    later = {"event_id": 2, "wbo_event_id": 102, "date": "2026-12-12T00:00:00Z"}
    evidence = Evidence(eligible={(4, 8, 12): [early, later], (1, 5, 9): [early]})
    args = (parts, {part.id: 1 for part in parts}, evidence)
    first = evaluate_holdout(*args, cutoff=date(2026, 12, 12), random_trials=80, seed=17)
    evidence.eligible[(4, 8, 12)] = [early] * 10 + [later] * 10
    repeated = evaluate_holdout(*args, cutoff=date(2026, 12, 12), random_trials=80, seed=17)
    assert first == repeated
    assert first["part_popularity_baseline"]["holdout_reported_combos"] == 1
    evidence.eligible[(3, 7, 11)] = [later]
    future = evaluate_holdout(*args, cutoff=date(2026, 12, 12), random_trials=80, seed=17)
    for method in ("ranking", "part_popularity_baseline", "no_evidence_baseline"):
        assert (
            first[method]["training_combo_event_support"]
            == future[method]["training_combo_event_support"]
        )
    assert (
        first["random_baseline"]["mean"]["training_combo_event_support"]
        == future["random_baseline"]["mean"]["training_combo_event_support"]
    )


@pytest.mark.parametrize("trials", [0, -1, 10001])
def test_random_trial_budget_is_bounded(trials):
    with pytest.raises(ValueError, match="random trials"):
        evaluate_holdout([], {}, Evidence(), cutoff=date(2026, 12, 12), random_trials=trials)


def test_organizer_evaluation_removes_same_account_history_and_unknown_events():
    parts = [
        Part(group * 3 + i, kind, f"{kind} {i}", catalog_available=True)
        for group, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(1, 4)
    ]

    def event(number, day):
        return {"event_id": number, "wbo_event_id": number, "date": f"2026-12-{day:02d}T00:00:00Z"}

    evidence = Evidence(
        eligible={
            (1, 4, 7): [event(1, 1), event(3, 12)],
            (2, 5, 8): [event(2, 2), event(4, 13)],
            (3, 6, 9): [event(5, 1), event(6, 12)],
        }
    )
    result = evaluate_organizers(
        parts,
        {p.id: 1 for p in parts},
        evidence,
        {"1": "a", "2": "b", "3": "a", "4": "b"},
        cutoff=date(2026, 12, 12),
        through=date(2026, 12, 13),
        random_trials=10,
    )
    assert result["unknown_event_ids"] == [5, 6]
    assert not result["skipped"]
    a, b = result["organizers"]
    assert a["organizer"] == "a" and [e["wbo_event_id"] for e in a["training_events"]] == [2]
    assert [e["wbo_event_id"] for e in a["holdout_events"]] == [3]
    assert b["organizer"] == "b" and [e["wbo_event_id"] for e in b["training_events"]] == [1]
    assert [e["wbo_event_id"] for e in b["holdout_events"]] == [4]
    assert (
        result["macro_average"]["ranking"]["mean_matched_combo_fraction"]
        == (a["ranking"]["holdout_reported_combos"] + b["ranking"]["holdout_reported_combos"]) / 6
    )


def test_variants_use_only_training_dates_accounts_and_distinct_event_support():
    parts = [
        Part(group * 3 + i, kind, f"{kind} {i}", catalog_available=True)
        for group, kind in enumerate(("blade", "ratchet", "bit"))
        for i in range(1, 4)
    ]
    old = [{"event_id": i, "wbo_event_id": i, "date": "2026-11-01T00:00:00Z"} for i in range(1, 5)]
    recent = [
        {"event_id": i, "wbo_event_id": i, "date": "2026-12-11T00:00:00Z"} for i in range(5, 8)
    ]
    later = {"event_id": 8, "wbo_event_id": 8, "date": "2026-12-13T00:00:00Z"}
    evidence = Evidence(
        eligible={
            (1, 4, 7): old[:],
            (2, 5, 8): old[:],
            (3, 6, 9): old[:],
            (1, 5, 9): recent + [later],
            (2, 6, 7): recent + [later],
            (3, 4, 8): recent + [later],
        }
    )
    accounts = {"1": "a", "2": "a", "3": "b", "4": "b", "5": "c", "6": "d", "7": "e", "8": "future"}
    args = (parts, {part.id: 1 for part in parts}, evidence)
    result = evaluate_holdout(
        *args,
        cutoff=date(2026, 12, 12),
        through=date(2026, 12, 13),
        random_trials=10,
        variant_organizers=accounts,
    )
    assert result["ranking"]["holdout_reported_combos"] == 0
    assert result["recency_weighting"]["holdout_reported_combos"] == 3
    assert result["organizer_diversity_weighting"]["holdout_reported_combos"] == 3
    assert result["part_level_evidence"]["holdout_reported_combos"] == 0
    for rows in evidence.eligible.values():
        rows.extend(rows[:])
    accounts["8"] = "a"
    repeated = evaluate_holdout(
        *args,
        cutoff=date(2026, 12, 12),
        through=date(2026, 12, 13),
        random_trials=10,
        variant_organizers=accounts,
    )
    assert result == repeated


def test_holdout_requires_events_on_both_sides():
    evidence = Evidence(
        eligible={
            (1, 2, 3): [{"event_id": 1, "wbo_event_id": 101, "date": "2026-12-12T00:00:00+00:00"}]
        }
    )
    with pytest.raises(ValueError, match="at least one eligible event on each side"):
        evaluate_holdout([], {}, evidence, cutoff=date(2026, 12, 12))
