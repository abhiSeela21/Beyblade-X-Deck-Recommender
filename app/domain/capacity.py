"""Application exact-combo capacity path; the frozen optimizer remains unchanged."""

from app.domain.large_search import MAX_CANDIDATES, search_large
from app.domain.models import Evidence, Part, Ruleset, normalize
from app.domain.ranking import recommend
from app.domain.rules import supported_inventory


def recommend_capacity(
    parts: list[Part],
    quantities: dict[int, int],
    evidence: Evidence,
    rules: Ruleset,
    *,
    preview: bool = False,
    limit: int = 3,
    max_nodes: int = 200_000,
    max_candidates: int = MAX_CANDIDATES,
) -> dict:
    """Use a reported-candidate certificate, then full exact search if necessary.

    Every fully reported deck outranks every deck with an unreported combo under
    the default objective. If the restricted exact search returns `limit` such
    decks, omitting unreported candidates cannot change the winners or their
    traversal order. Otherwise search the full space with bounded exact pruning.
    This certificate does not apply to alternative scoring methods.
    """
    if limit < 1:
        raise ValueError("Request at least one lineup.")
    options = {"preview": preview, "limit": limit, "max_nodes": max_nodes}
    usable, _ = supported_inventory(parts, quantities, rules)
    groups = [[p for p in usable if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    full_count = len(groups[0]) * len(groups[1]) * len(groups[2])
    # Equal normalized names can depend on input order in unrestricted search,
    # whereas allowed_keys starts in ID order. Do not certify ambiguous ties.
    unique_names = all(len({normalize(p.name) for p in group}) == len(group) for group in groups)
    if (
        full_count <= 5000
        or (not rules.verified and not preview)
        or any(len({p.identity for p in group}) < 3 for group in groups)
    ):
        return recommend(parts, quantities, evidence, rules, **options)

    reported = {key for key, rows in evidence.eligible.items() if rows}
    result = recommend(parts, quantities, evidence, rules, allowed_keys=reported, **options)
    if (
        unique_names
        and result["status"] in {"ok", "provisional"}
        and len(result["lineups"]) == limit
    ):
        return {
            **result,
            "candidate_count": full_count,
            "search_space": {
                "strategy": "certified_reported_candidates",
                "searched_candidates": result["candidate_count"],
                "full_candidates": full_count,
                "fully_reported_lineups": limit,
            },
        }
    return search_large(
        parts, quantities, evidence, rules, max_candidates=max_candidates, **options
    )
