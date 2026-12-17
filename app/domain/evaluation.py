"""Compare the top lineup against later reports without using them to rank it."""

from datetime import UTC, date, datetime
from random import Random
from statistics import mean

from app.domain.core_scoring import core_scorers
from app.domain.models import RULESET, Combo, Evidence, Part, normalize
from app.domain.ranking import recommend, recommend_diverse
from app.domain.rules import lineup_errors, supported_inventory


def evaluate_holdout(
    parts: list[Part],
    quantities: dict[int, int],
    evidence: Evidence,
    *,
    cutoff: date,
    through: date | None = None,
    random_trials: int = 500,
    seed: int = 0,
    variant_organizers: dict[str, str] | None = None,
    compare_alternatives: bool = False,
    compare_core: bool = False,
) -> dict:
    if not 1 <= random_trials <= 10_000:
        raise ValueError("Use between 1 and 10,000 random trials.")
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

    def rank(ranking_evidence: Evidence, score_combo=None) -> list[tuple[int, int, int]]:
        result = recommend(
            parts, quantities, ranking_evidence, RULESET, limit=1, score_combo=score_combo
        )
        if result["status"] == "search_limit" or not result["lineups"]:
            raise ValueError(f"Cannot evaluate inventory: {result['status']}. {result['message']}")
        return [tuple(combo["part_ids"]) for combo in result["lineups"][0]["combos"]]

    def measure(keys: list[tuple[int, int, int]]) -> dict:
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
    ranked_keys = rank(training)
    stable_keys = rank(Evidence())
    part_events: dict[int, set[int]] = {}
    for key, rows in training.eligible.items():
        for part_id in key:
            part_events.setdefault(part_id, set()).update(event["event_id"] for event in rows)
    groups = [
        sorted(
            [part for part in usable_parts if part.kind == kind],
            key=lambda part: part.id,
        )
        for kind in ("blade", "ratchet", "bit")
    ]
    popular_groups = []
    for group in groups:
        selected = []
        identities = set()
        for part in sorted(
            group,
            key=lambda part: (-len(part_events.get(part.id, set())), normalize(part.name), part.id),
        ):
            if part.identity not in identities:
                selected.append(part)
                identities.add(part.identity)
            if len(selected) == 3:
                break
        popular_groups.append(selected)
    popular_combos = [Combo(*items) for items in zip(*popular_groups, strict=True)]
    if lineup_errors(popular_combos, quantities, RULESET):
        raise ValueError("Part-popularity baseline could not build a valid lineup.")

    rng = Random(seed)
    random_results = []
    for _ in range(random_trials * 100):
        sampled_groups = [rng.sample(group, 3) for group in groups]
        combos = [Combo(*items) for items in zip(*sampled_groups, strict=True)]
        if lineup_errors(combos, quantities, RULESET):
            continue
        random_results.append(measure([combo.key for combo in combos]))
        if len(random_results) == random_trials:
            break
    if len(random_results) != random_trials:
        raise ValueError("Random baseline could not sample enough valid lineups.")
    ranked_metrics = measure(ranked_keys)
    random_summary = {
        "trials": random_trials,
        "seed": seed,
        "mean": {metric: mean(row[metric] for row in random_results) for metric in ranked_metrics},
        "range": {
            metric: [
                min(row[metric] for row in random_results),
                max(row[metric] for row in random_results),
            ]
            for metric in ranked_metrics
            if metric.startswith("holdout_")
        },
        "fraction_matching_or_exceeding_ranker": {
            metric: mean(row[metric] >= ranked_metrics[metric] for row in random_results)
            for metric in ranked_metrics
            if metric.startswith("holdout_")
        },
    }
    variants = {}
    if variant_organizers is not None:
        unique_training = {
            key: {event["event_id"]: event for event in rows}
            for key, rows in training.eligible.items()
        }

        def recency(combo):
            rows = unique_training.get(combo.key, {})
            weighted = sum(
                round(1_000_000 * 2 ** (-(cutoff - dates[event_id]).days / 14)) for event_id in rows
            )
            return int(bool(rows)), weighted

        def diversity(combo):
            rows = unique_training.get(combo.key, {})
            accounts = {
                variant_organizers[str(event["wbo_event_id"])]
                for event in rows.values()
                if str(event["wbo_event_id"]) in variant_organizers
            }
            return int(bool(rows)), len(accounts)

        def part_support(combo):
            return sum(len(part_events.get(part.id, set())) for part in combo.parts), len(
                unique_training.get(combo.key, {})
            )

        for name, scorer in (
            ("recency_weighting", recency),
            ("organizer_diversity_weighting", diversity),
            ("part_level_evidence", part_support),
        ):
            variants[name] = measure(rank(training, scorer))
        variants["variant_settings"] = {
            "recency_half_life_days": 14,
            "recency_weight_scale": 1_000_000,
            "recency_reference_utc": cutoff.isoformat(),
            "unknown_training_organizer_event_ids": sorted(
                {
                    event["wbo_event_id"]
                    for rows in unique_training.values()
                    for event in rows.values()
                    if str(event["wbo_event_id"]) not in variant_organizers
                }
            ),
        }
    alternatives = {}
    core_comparison = {}
    if compare_core:
        methods = {"current_exact": {"metrics": ranked_metrics, "part_ids": ranked_keys}}
        reported_keys = {key for key, rows in training.eligible.items() if rows}
        scorers = core_scorers(training, k=3)
        for name, scorer in (*scorers.items(), ("exact_reported_control", None)):
            restricted = name != "blade_bit"
            result = recommend(
                parts,
                quantities,
                training,
                RULESET,
                limit=1,
                score_combo=scorer,
                allowed_keys=reported_keys if restricted else None,
            )
            keys = [
                tuple(combo["part_ids"]) for deck in result["lineups"] for combo in deck["combos"]
            ]
            methods[name] = {
                "status": result["status"],
                "metrics": measure(keys) if keys else None,
                "part_ids": keys,
                "reported_candidates_only": restricted,
            }
        core_comparison = {
            "core_comparison": {
                "settings": {
                    "k": 3,
                    "counting_unit": "distinct eligible exact-combo/event entry",
                    "score_denominator": sum(
                        len({row["event_id"] for row in rows})
                        for rows in training.eligible.values()
                    ),
                    "prior": "blade_bit_share * global_ratchet_share",
                    "objective": "sum of combo scores; stable ties; shared legal deck search",
                },
                "methods": methods,
            }
        }
    if compare_alternatives:
        for name, builder in (("current", recommend), ("diverse", recommend_diverse)):
            result = builder(parts, quantities, training, RULESET, limit=3)
            if result["status"] == "search_limit":
                raise ValueError("Alternative comparison exceeded its search budget.")
            keys = [
                [tuple(combo["part_ids"]) for combo in deck["combos"]] for deck in result["lineups"]
            ]
            alternatives[name] = {
                "lineup_count": len(keys),
                "per_lineup": [measure(deck) for deck in keys],
                "union": measure(sorted({key for deck in keys for key in deck})),
                "distinct_combos_offered": len({key for deck in keys for key in deck}),
            }
        alternatives = {"alternative_comparison": alternatives}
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
        "ranking": ranked_metrics,
        "no_evidence_baseline": measure(stable_keys),
        "part_popularity_baseline": measure([combo.key for combo in popular_combos]),
        "random_baseline": random_summary,
        **variants,
        **alternatives,
        **core_comparison,
    }


def evaluate_organizers(
    parts,
    quantities,
    evidence,
    organizers,
    *,
    cutoff,
    through,
    random_trials=500,
    seed=0,
    compare_variants=False,
):
    """Give each known announcement account one vote within a dated test window."""
    known = Evidence(
        eligible={
            key: [event for event in rows if str(event["wbo_event_id"]) in organizers]
            for key, rows in evidence.eligible.items()
        }
    )
    test_groups = sorted(
        {
            organizers[str(event["wbo_event_id"])]
            for rows in known.eligible.values()
            for event in rows
            if cutoff <= datetime.fromisoformat(event["date"]).astimezone(UTC).date() <= through
        }
    )
    results, skipped = [], []
    for group in test_groups:
        eligible = {}
        for key, rows in known.eligible.items():
            eligible[key] = [
                event
                for event in rows
                if (
                    datetime.fromisoformat(event["date"]).astimezone(UTC).date() < cutoff
                    and organizers[str(event["wbo_event_id"])] != group
                )
                or (
                    datetime.fromisoformat(event["date"]).astimezone(UTC).date() >= cutoff
                    and organizers[str(event["wbo_event_id"])] == group
                )
            ]
        training_exists = any(
            datetime.fromisoformat(event["date"]).astimezone(UTC).date() < cutoff
            for rows in eligible.values()
            for event in rows
        )
        if not training_exists:
            skipped.append(
                {"organizer": group, "reason": "No earlier events from other known organizers."}
            )
            continue
        result = evaluate_holdout(
            parts,
            quantities,
            Evidence(eligible=eligible),
            cutoff=cutoff,
            through=through,
            random_trials=random_trials,
            seed=seed,
            variant_organizers=organizers if compare_variants else None,
        )
        results.append({"organizer": group, **result})
    methods = ("ranking", "no_evidence_baseline", "part_popularity_baseline", "random_baseline")
    if compare_variants:
        methods += ("recency_weighting", "organizer_diversity_weighting", "part_level_evidence")
    summary = {}
    if results:
        for method in methods:
            metrics = [
                row[method]["mean"] if method == "random_baseline" else row[method]
                for row in results
            ]
            summary[method] = {
                "mean_matched_combo_fraction": mean(
                    metric["holdout_reported_combos"] / 3 for metric in metrics
                ),
                "mean_combo_event_support_per_test_event": mean(
                    metric["holdout_combo_event_support"] / len(row["holdout_events"])
                    for row, metric in zip(results, metrics, strict=True)
                ),
            }
    return {
        "organizers": results,
        "skipped": skipped,
        "macro_average": summary,
        "unknown_event_ids": sorted(
            {
                event["wbo_event_id"]
                for rows in evidence.eligible.values()
                for event in rows
                if str(event["wbo_event_id"]) not in organizers
            }
        ),
    }
