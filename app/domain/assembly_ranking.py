"""Application assembly search with unchanged exact reporting objective."""

from app.domain.assemblies import Build, build_errors, candidate_builds, deck_errors, part_issue
from app.domain.capacity import recommend_capacity
from app.domain.large_search import search_candidates
from app.domain.models import normalize

MAX_CANDIDATES = 250_000


def recommend_assemblies(
    parts,
    quantities,
    evidence,
    rules,
    *,
    preview=False,
    limit=3,
    max_nodes=200_000,
    max_candidates=None,
):
    if limit < 1:
        raise ValueError("Request at least one lineup.")
    cap = MAX_CANDIDATES if max_candidates is None else min(MAX_CANDIDATES, max_candidates)
    owned = [p for p in parts if quantities.get(p.id, 0) > 0]
    if (not rules.verified and not preview) or all(
        p.configuration == "conventional"
        and not getattr(p, "simple", False)
        and not getattr(p, "simple_ratchets_only", False)
        for p in owned
    ):
        return recommend_capacity(
            parts,
            quantities,
            evidence,
            rules,
            preview=preview,
            limit=limit,
            max_nodes=max_nodes,
            max_candidates=cap,
        )
    warnings = [issue for p in owned if (issue := part_issue(p, rules))]
    candidates = []
    for build in candidate_builds(parts, quantities, rules):
        candidates.append(build)
        if len(candidates) > cap:
            break
    if len(candidates) > cap:
        # All reported builds can still certify the requested fully reported decks.
        by_id = {p.id: p for p in owned}
        reported = []
        unique_names = len({(p.kind, normalize(p.name)) for p in owned}) == len(owned)
        for key, rows in evidence.eligible.items():
            if not rows or any(pid not in by_id for pid in key):
                continue
            try:
                build = Build(tuple(by_id[pid] for pid in key))
            except ValueError:
                continue
            if not build_errors(build, rules):
                reported.append(build)
        if unique_names and len(reported) <= 5000:
            result = search_candidates(
                reported,
                quantities,
                evidence,
                rules,
                preview=preview,
                limit=limit,
                max_nodes=max_nodes,
                warnings=warnings,
                validate=deck_errors,
            )
            if len(result["lineups"]) == limit and all(
                deck["reported_combos"] == 3 for deck in result["lineups"]
            ):
                result.pop("candidate_count", None)
                result["search_space"] = {
                    "strategy": "certified_reported_assemblies",
                    "searched_candidates": len(reported),
                    "full_candidates_exceed": cap,
                }
                return result
        return {
            "status": "search_limit",
            "ruleset": rules.id,
            "rules_verified": rules.verified,
            "lineups": [],
            "warnings": warnings,
            "message": f"Search exceeds {cap:,} candidate builds. Reduce the inventory.",
        }
    return search_candidates(
        candidates,
        quantities,
        evidence,
        rules,
        preview=preview,
        limit=limit,
        max_nodes=max_nodes,
        warnings=warnings,
        validate=deck_errors,
    )
