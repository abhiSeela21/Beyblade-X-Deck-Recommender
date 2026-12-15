"""Compare the top lineup against later reports without using them to rank it."""

from datetime import UTC, date, datetime

from app.domain.models import RULESET, Evidence, Part
from app.domain.ranking import recommend
from app.domain.rules import supported_inventory


def evaluate_holdout(
    parts: list[Part],
    quantities: dict[int, int],
    evidence: Evidence,
    *,
    cutoff: date,
    through: date | None = None,
) -> dict:
    if through is not None and through < cutoff:
        raise ValueError("The holdout end date must be on or after the cutoff.")

    events = {event["event_id"]: event for rows in evidence.eligible.values() for event in rows}
    dates = {
        event_id: datetime.fromisoformat(event["date"]).astimezone(UTC).date()
        for event_id, event in events.items()
    }
    training_ids = {event_id for event_id, day in dates.items() if day < cutoff}
    holdout_ids = {
        event_id
        for event_id, day in dates.items()
        if day >= cutoff and (through is None or day <= through)
    }
    if not training_ids or not holdout_ids:
        raise ValueError("The date split needs at least one eligible event on each side.")

    training = Evidence()
    holdout: dict[tuple[int, int, int], set[int]] = {}
    for key, rows in evidence.eligible.items():
        for event in rows:
            event_id = event["event_id"]
            if event_id in training_ids:
                training.eligible.setdefault(key, []).append(event)
            elif event_id in holdout_ids:
                holdout.setdefault(key, set()).add(event_id)

    def measure(ranking_evidence: Evidence) -> dict:
        result = recommend(parts, quantities, ranking_evidence, RULESET, limit=1)
        if not result["lineups"]:
            raise ValueError(f"Cannot evaluate inventory: {result['status']}. {result['message']}")
        keys = [tuple(combo["part_ids"]) for combo in result["lineups"][0]["combos"]]
        training_support = [
            len({event["event_id"] for event in training.eligible.get(key, [])}) for key in keys
        ]
        hits = [holdout.get(key, set()) for key in keys]
        return {
            "training_reported_combos": sum(map(bool, training_support)),
            "training_combo_event_support": sum(training_support),
            "holdout_reported_combos": sum(bool(event_ids) for event_ids in hits),
            "holdout_combo_event_support": sum(map(len, hits)),
            "holdout_events_with_a_hit": len(set().union(*hits)),
        }

    def cohort(ids: set[int]) -> list[dict]:
        return [
            {
                "wbo_event_id": events[event_id]["wbo_event_id"],
                "date_utc": dates[event_id].isoformat(),
            }
            for event_id in sorted(ids, key=lambda event_id: (dates[event_id], event_id))
        ]

    usable_parts, _ = supported_inventory(parts, quantities, RULESET)
    usable_ids = {part.id for part in usable_parts}
    return {
        "ruleset": RULESET.id,
        "cutoff_utc": cutoff.isoformat(),
        "holdout_through_utc": through.isoformat() if through else None,
        "training_events": cohort(training_ids),
        "holdout_events": cohort(holdout_ids),
        "holdout_distinct_combos": len(holdout),
        "holdout_combos_buildable_from_inventory": sum(
            usable_ids.issuperset(key) for key in holdout
        ),
        "ranking": measure(training),
        "no_evidence_baseline": measure(Evidence()),
    }
