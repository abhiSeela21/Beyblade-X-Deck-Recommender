"""Exact top-k backtracking; evidence coverage precedes event support."""

from collections.abc import Callable
from itertools import product

from app.domain.models import Combo, Evidence, Part, Ruleset
from app.domain.rules import lineup_errors, supported_inventory


def recommend(
    parts: list[Part],
    quantities: dict[int, int],
    evidence: Evidence,
    rules: Ruleset,
    *,
    preview: bool = False,
    limit: int = 3,
    max_nodes: int = 200_000,
    score_combo: Callable[[Combo], tuple[int, int]] | None = None,
    alternative_to: tuple[frozenset[tuple[int, int, int]], ...] = (),
    minimum_reported: int = 0,
    allowed_keys: set[tuple[int, int, int]] | None = None,
) -> dict:
    base = {"ruleset": rules.id, "rules_verified": rules.verified, "lineups": []}
    if not rules.verified and not preview:
        return {**base, "status": "unsupported_ruleset", "message": rules.note, "warnings": []}
    usable, warnings = supported_inventory(parts, quantities, rules)
    groups = [[p for p in usable if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    shortages = []
    for kind, group in zip(("blades", "ratchets", "bits"), groups, strict=True):
        distinct = len({p.identity for p in group})
        if distinct < 3:
            shortages.append(f"Need 3 distinct supported {kind}; found {distinct}.")
    if shortages:
        return {
            **base,
            "status": "insufficient_inventory",
            "message": " ".join(shortages),
            "warnings": warnings,
        }
    if allowed_keys is not None:
        by_id = {part.id: part for part in usable}
        candidates = [
            Combo(*(by_id[i] for i in key))
            for key in sorted(allowed_keys)
            if all(i in by_id for i in key)
            and tuple(by_id[i].kind for i in key) == ("blade", "ratchet", "bit")
        ]
    else:
        candidates = None
    candidate_count = (
        len(candidates)
        if candidates is not None
        else (len(groups[0]) * len(groups[1]) * len(groups[2]))
    )
    if candidate_count > 5000:
        return {
            **base,
            "status": "search_limit",
            "message": "Limit the inventory to 5,000 candidate combos.",
            "warnings": warnings,
        }
    if candidates is None:
        candidates = [Combo(*items) for items in product(*groups)]

    def support(combo: Combo) -> int:
        return len({row["event_id"] for row in evidence.eligible.get(combo.key, [])})

    candidate_scores = {
        combo.key: score_combo(combo)
        if score_combo
        else (int(bool(support(combo))), support(combo))
        for combo in candidates
    }
    candidates.sort(key=lambda c: (*(-value for value in candidate_scores[c.key]), c.sort_key))
    scores = [candidate_scores[combo.key] for combo in candidates]
    masks = [frozenset(p.identity for p in c.parts) for c in candidates]
    winners: list[tuple[tuple[int, int], int, list[Combo]]] = []
    visits = 0
    serial = 0

    def search(start: int, selected: list[Combo], used: frozenset, score: tuple[int, int]):
        nonlocal visits, serial
        visits += 1
        if visits > max_nodes:
            raise OverflowError
        if any(sum(combo.key in previous for combo in selected) > 1 for previous in alternative_to):
            return
        needed = 3 - len(selected)
        if not needed:
            keys = {combo.key for combo in selected}
            if any(len(keys & previous) > 1 for previous in alternative_to):
                return
            if sum(bool(support(combo)) for combo in selected) < minimum_reported:
                return
            if lineup_errors(selected, quantities, rules, preview=preview):
                return
            serial += 1
            winners.append((score, serial, selected[:]))
            winners.sort(key=lambda row: (-row[0][0], -row[0][1], row[1]))
            del winners[limit:]
            return
        if len(candidates) - start < needed:
            return
        optimistic = (
            score[0] + sum(s[0] for s in scores[start : start + needed]),
            score[1] + sum(s[1] for s in scores[start : start + needed]),
        )
        # Equal scores encountered later lose the stable traversal-order tie break.
        if len(winners) == limit and optimistic <= winners[-1][0]:
            return
        for index in range(start, len(candidates) - needed + 1):
            if used.isdisjoint(masks[index]):
                value = scores[index]
                search(
                    index + 1,
                    [*selected, candidates[index]],
                    used | masks[index],
                    (score[0] + value[0], score[1] + value[1]),
                )

    try:
        search(0, [], frozenset(), (0, 0))
    except OverflowError:
        return {
            **base,
            "status": "search_limit",
            "message": "Search limit reached. Reduce the inventory.",
            "warnings": warnings,
        }
    decks = []
    for _score, _, combos in winners:
        decks.append(
            {
                "reported_combos": sum(bool(support(combo)) for combo in combos),
                "event_support": sum(support(combo) for combo in combos),
                "combos": [
                    {
                        "label": combo.label,
                        "part_ids": list(combo.key),
                        "events": evidence.eligible.get(combo.key, []),
                        "broader_events": evidence.broader.get(combo.key, []),
                        "event_support": support(combo),
                        "evidence_status": "reported" if support(combo) else "unreported_in_scope",
                    }
                    for combo in combos
                ],
            }
        )
    status = "ok" if rules.verified else "provisional"
    if not decks and allowed_keys is not None:
        return {
            **base,
            "status": "insufficient_evidence",
            "message": "No legal three-combo deck exists in the allowed evidence candidates.",
            "warnings": warnings,
            "candidate_count": len(candidates),
        }
    return {
        **base,
        "status": status if decks else "insufficient_inventory",
        "lineups": decks,
        "message": (
            "Ranked by reported-combo coverage, then distinct-event support. "
            "Equal scores use a stable ordering; they do not imply a performance difference."
        ),
        "warnings": warnings,
        "candidate_count": len(candidates),
    }


def recommend_diverse(parts, quantities, evidence, rules, *, limit=3, **options):
    """Keep the current first choice; vary exact combos at equal reporting coverage.

    Greedily choose the best remaining lineup with at most one shared exact combo
    with each previous choice. Fewer results are returned when this is infeasible.
    """
    if limit < 1:
        raise ValueError("Request at least one lineup.")
    first = recommend(parts, quantities, evidence, rules, limit=1, **options)
    if not first["lineups"]:
        return first
    minimum = first["lineups"][0]["reported_combos"]
    if not minimum:
        return {**first, "message": "No reported combos support evidence-based alternatives."}
    decks = first["lineups"][:]
    while len(decks) < limit:
        prior = tuple(
            frozenset(tuple(combo["part_ids"]) for combo in deck["combos"]) for deck in decks
        )
        result = recommend(
            parts,
            quantities,
            evidence,
            rules,
            limit=1,
            alternative_to=prior,
            minimum_reported=minimum,
            **options,
        )
        if not result["lineups"]:
            if result["status"] == "search_limit":
                return {
                    **first,
                    "lineups": decks,
                    "status": "search_limit",
                    "message": result["message"],
                }
            break
        decks.extend(result["lineups"])
    return {
        **first,
        "lineups": decks,
        "message": (
            "Current first choice, followed by evidence-ranked alternatives with the same "
            "reported-combo coverage and at most one shared combo between lineups. "
            "Fewer alternatives may be available."
        ),
    }
