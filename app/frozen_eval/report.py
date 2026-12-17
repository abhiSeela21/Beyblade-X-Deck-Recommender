"""Metrics use only saved predictions; unsupported observations remain visible."""

from itertools import combinations


def keys(result):
    return [tuple(c["part_ids"]) for deck in result["lineups"] for c in deck["combos"]]


def measure(result, validated):
    if not result["lineups"]:
        return None
    held = {tuple(row["parts"]): set(row["events"]) for row in validated["eligible"]}
    predicted = keys(result)
    per_event = {
        event: sum(event in held.get(key, set()) for key in predicted)
        for event in sorted(validated["event_organizers"])
    }
    hits = sum(n > 0 for n in per_event.values())
    by_organizer = {}
    for event, support in per_event.items():
        org = validated["event_organizers"][event]
        row = by_organizer.setdefault(org, {"events": 0, "events_hit": 0, "combo_event_support": 0})
        row["events"] += 1
        row["events_hit"] += int(support > 0)
        row["combo_event_support"] += support
    return {
        "matched_combos": sum(bool(held.get(key)) for key in predicted),
        "predicted_combos": len(predicted),
        "combo_coverage": sum(bool(held.get(key)) for key in predicted) / 3,
        "combo_event_support": sum(per_event.values()),
        "events_hit": hits,
        "events": len(per_event),
        "event_hit_rate": hits / len(per_event),
        "per_event": per_event,
        "per_organizer": by_organizer,
    }


def summarize(predictions, hindsight, validated):
    profiles = {}
    failures = []
    for name, prediction in sorted(predictions["profiles"].items()):
        methods = {}
        for method, result in sorted(prediction["methods"].items()):
            metrics = measure(result, validated)
            methods[method] = {"status": result["status"], "metrics": metrics}
            if metrics is None:
                failures.append(
                    {
                        "profile": name,
                        "phase": "prediction",
                        "method": method,
                        "status": result["status"],
                        "message": result["message"],
                    }
                )
        paired = {}
        for left, right in combinations(methods, 2):
            a, b = methods[left]["metrics"], methods[right]["metrics"]
            paired[f"{right}_minus_{left}"] = (
                {
                    event: b["per_event"][event] - a["per_event"][event]
                    for event in sorted(validated["event_organizers"])
                }
                if a is not None and b is not None
                else None
            )
        oracle = {
            scope: {
                "status": result["status"],
                "mode": result["mode"],
                "metrics": measure(result, validated),
            }
            for scope, result in sorted(hindsight["profiles"][name].items())
        }
        for scope, result in sorted(hindsight["profiles"][name].items()):
            if not result["lineups"]:
                failures.append(
                    {
                        "profile": name,
                        "phase": "hindsight",
                        "method": scope,
                        "status": result["status"],
                        "message": result["message"],
                    }
                )
        offline = prediction["current_exact_offline_diagnostic"]
        profiles[name] = {
            "methods": methods,
            "paired_event_support_differences": paired,
            "hindsight": oracle,
            "current_exact_offline_diagnostic": {
                "mode": offline["mode"],
                "metrics": measure(offline, validated),
            }
            if offline is not None
            else None,
        }
    organizers = {}
    for organizer in validated["event_organizers"].values():
        organizers[organizer] = organizers.get(organizer, 0) + 1
    return {
        "profiles": profiles,
        "failures": failures,
        "search_failures": [failure for failure in failures if failure["status"] == "search_limit"],
        "organizer_coverage": {"organizers": len(organizers), "events_by_organizer": organizers},
        "observation_counts": validated["counts"],
        "excluded_observations": validated["exclusions"],
        "interpretation": "Exact build recurrence in qualifying reports, not battle win rates. "
        "Unsupported builds remain in event denominators. No scoring promotion is automatic.",
    }
