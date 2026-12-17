from datetime import date
from fractions import Fraction

import pytest

from app.domain.core_scoring import core_scorers
from app.domain.evaluation import evaluate_holdout
from app.domain.models import RULESET, Combo, Evidence, Part
from app.domain.ranking import recommend


def test_core_pools_ratchets_without_double_counting_events():
    parts = [Part(1, "blade", "B"), Part(2, "ratchet", "R"), Part(3, "bit", "T")]
    combo = Combo(*parts)
    evidence = Evidence(
        eligible={
            (1, 2, 3): [{"event_id": 1}] * 5,
            (1, 4, 3): [{"event_id": 1}, {"event_id": 2}],
            (5, 4, 6): [{"event_id": 3}],
        }
    )
    scorers = core_scorers(evidence)
    assert scorers["blade_bit"](combo) == (Fraction(3, 4), 0)
    assert scorers["adaptive_blend"](combo) == (Fraction(13, 64), 0)
    unseen_ratchet = Combo(parts[0], Part(9, "ratchet", "Other"), parts[2])
    assert scorers["adaptive_blend"](unseen_ratchet) == (0, 0)
    assert core_scorers(Evidence())["adaptive_blend"](combo) == (0, 0)


@pytest.mark.parametrize("k", [0, -1, 2.5, True])
def test_blend_rejects_invalid_k(k):
    with pytest.raises(ValueError, match="positive integer"):
        core_scorers(Evidence(), k=k)


def test_comparison_keeps_future_reports_out_of_all_three_selections():
    parts = [
        Part(g * 3 + n, kind, f"{kind} {n}", catalog_available=True)
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for n in range(1, 4)
    ]
    early = {"event_id": 1, "wbo_event_id": 101, "date": "2026-12-01T00:00:00Z"}
    later = {"event_id": 2, "wbo_event_id": 102, "date": "2026-12-13T00:00:00Z"}
    evidence = Evidence(
        eligible={
            (1, 4, 7): [early, later],
            (2, 5, 8): [early],
            (3, 6, 9): [early],
        }
    )

    def evaluate():
        return evaluate_holdout(
            parts,
            {p.id: 1 for p in parts},
            evidence,
            cutoff=date(2026, 12, 12),
            random_trials=2,
            compare_core=True,
        )["core_comparison"]

    before = evaluate()
    evidence.eligible[(1, 5, 9)] = [later] * 100
    after = evaluate()
    for name in before["methods"]:
        assert before["methods"][name]["part_ids"] == after["methods"][name]["part_ids"]
    assert before["settings"]["score_denominator"] == 3
    assert all(
        key in {(1, 4, 7), (2, 5, 8), (3, 6, 9)}
        for key in before["methods"]["adaptive_blend"]["part_ids"]
    )


def test_reported_gate_excludes_high_scoring_unseen_build_and_abstains_when_infeasible():
    parts = [
        Part(g * 3 + n, kind, f"{kind} {n}", catalog_available=True)
        for g, kind in enumerate(("blade", "ratchet", "bit"))
        for n in range(1, 4)
    ]
    allowed = {(1, 4, 7), (2, 5, 8), (3, 6, 9)}

    def score(combo):
        return (1 if combo.key in allowed else 1000), 0

    options = dict(limit=1, score_combo=score)
    result = recommend(
        parts, {p.id: 1 for p in parts}, Evidence(), RULESET, allowed_keys=allowed, **options
    )
    assert result["status"] == "ok"
    assert {tuple(c["part_ids"]) for c in result["lineups"][0]["combos"]} == allowed
    impossible = recommend(
        parts,
        {p.id: 1 for p in parts},
        Evidence(),
        RULESET,
        allowed_keys={(1, 4, 7), (1, 5, 8), (1, 6, 9)},
        **options,
    )
    assert impossible["status"] == "insufficient_evidence"
    assert impossible["lineups"] == []
