"""Subprocess entry point: import only verified frozen domain code from a temp tree."""

import json
import sys


def execute(payload):
    from app.domain.core_scoring import core_scorers
    from app.domain.models import RULESET, Evidence, Part, normalize
    from app.domain.ranking import recommend
    from app.domain.rules import supported_inventory

    frozen = payload["snapshot"]
    parts = [Part(*row) for row in frozen["catalog"]]
    training = Evidence(
        eligible={
            tuple(row["parts"]): [{"event_id": event} for event in row["events"]]
            for row in frozen["eligible_training_entries"]
        }
    )
    scorers = core_scorers(training, k=3)
    output = {}
    for profile in frozen["profiles"]:
        quantities = {int(pid): n for pid, n in payload["inventories"][profile].items()}
        owned_parts = [p for p in parts if p.id in quantities]
        usable, _ = supported_inventory(owned_parts, quantities, RULESET)
        unique_names = len({(p.kind, normalize(p.name)) for p in usable}) == len(usable)

        def search(
            evidence, scorer=None, allowed=None, *, owned_parts=owned_parts, quantities=quantities
        ):
            return recommend(
                owned_parts,
                quantities,
                evidence,
                RULESET,
                limit=1,
                max_nodes=frozen["search"]["max_nodes"],
                score_combo=scorer,
                allowed_keys=allowed,
            )

        def diagnostic(evidence, allowed=None, *, unique_names=unique_names, search=search):
            result = search(evidence, allowed=allowed)
            result["mode"] = "frozen_search"
            if result["status"] == "search_limit" and allowed is None and unique_names:
                restricted = search(evidence, allowed=set(evidence.eligible))
                if restricted["lineups"] and restricted["lineups"][0]["reported_combos"] == 3:
                    restricted["production_status"] = result["status"]
                    restricted["mode"] = "certified_offline_reported_objective"
                    return restricted
            return result

        if payload["task"] == "predictions":
            methods = {}
            for name, scorer, allowed in (
                ("current_exact", None, None),
                ("blade_bit", scorers["blade_bit"], None),
                ("fixed_blend", scorers["adaptive_blend"], set(training.eligible)),
            ):
                result = search(training, scorer, allowed)
                result["mode"] = "frozen_search"
                methods[name] = result
            # This optional diagnostic does not replace a failed production result.
            current = methods["current_exact"]
            offline = None
            if current["status"] == "search_limit" and unique_names:
                restricted = search(training, allowed=set(training.eligible))
                if restricted["lineups"] and restricted["lineups"][0]["reported_combos"] == 3:
                    restricted["mode"] = "certified_offline_reported_objective"
                    offline = restricted
            output[profile] = {"methods": methods, "current_exact_offline_diagnostic": offline}
        elif payload["task"] == "hindsight":
            held = Evidence(
                eligible={
                    tuple(row["parts"]): [{"event_id": event} for event in row["events"]]
                    for row in payload["heldout"]
                }
            )
            output[profile] = {
                "all_builds": diagnostic(held),
                "training_reported_builds": diagnostic(held, set(training.eligible)),
            }
        else:
            raise ValueError("Unknown frozen worker task.")
    return {"profiles": output, "ruleset": RULESET.id}


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[1])
    print(json.dumps(execute(json.load(sys.stdin))))
