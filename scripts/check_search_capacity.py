"""Read-only public-catalog capacity check, using frozen training and no holdouts.

Run from the repository root: .venv/bin/python -m scripts.check_search_capacity
All supported catalog quantities are synthetic ones, not the owner's inventory.
"""

import json
from pathlib import Path
from time import perf_counter

from app.domain.capacity import recommend_capacity
from app.domain.models import RULESET, Evidence, Part
from app.domain.ranking import recommend


def main():
    frozen = json.loads(Path("data/frozen/recommendations-2026-12-17.json").read_text())
    parts = [Part(*row) for row in frozen["catalog"]]
    evidence = Evidence(
        eligible={
            tuple(row["parts"]): [{"event_id": event} for event in row["events"]]
            for row in frozen["eligible_training_entries"]
        }
    )
    quantities = {part.id: 1 for part in parts}
    results = {}
    for name, method in (("frozen_reference", recommend), ("application", recommend_capacity)):
        start = perf_counter()
        result = method(parts, quantities, evidence, RULESET)
        results[name] = {
            "status": result["status"],
            "seconds": round(perf_counter() - start, 4),
            "candidate_count": result.get("candidate_count"),
            "search_space": result.get("search_space"),
            "lineup_objectives": [
                [deck["reported_combos"], deck["event_support"]] for deck in result["lineups"]
            ],
        }
    print(json.dumps({"profile": "synthetic_public_catalog", "results": results}, indent=2))


if __name__ == "__main__":
    main()
