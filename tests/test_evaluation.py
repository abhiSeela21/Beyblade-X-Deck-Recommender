from datetime import date

import pytest

from app.domain.evaluation import evaluate_holdout
from app.domain.models import Evidence, Part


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


def test_holdout_requires_events_on_both_sides():
    evidence = Evidence(
        eligible={
            (1, 2, 3): [{"event_id": 1, "wbo_event_id": 101, "date": "2026-12-12T00:00:00+00:00"}]
        }
    )
    with pytest.raises(ValueError, match="at least one eligible event on each side"):
        evaluate_holdout([], {}, evidence, cutoff=date(2026, 12, 12))
