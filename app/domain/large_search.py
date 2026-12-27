"""Bounded exact search over the complete supported Cartesian candidate space."""

from collections import Counter
from itertools import product

from app.domain.models import Combo, Evidence, Part, Ruleset
from app.domain.rules import lineup_errors, supported_inventory

MAX_CANDIDATES = 250_000


def search_large(
    parts: list[Part],
    quantities: dict[int, int],
    evidence: Evidence,
    rules: Ruleset,
    *,
    preview: bool,
    limit: int,
    max_nodes: int,
    max_candidates: int = MAX_CANDIDATES,
) -> dict:
    usable, warnings = supported_inventory(parts, quantities, rules)
    groups = [[p for p in usable if p.kind == kind] for kind in ("blade", "ratchet", "bit")]
    count = len(groups[0]) * len(groups[1]) * len(groups[2])
    base = {
        "ruleset": rules.id,
        "rules_verified": rules.verified,
        "lineups": [],
        "warnings": warnings,
        "candidate_count": count,
    }
    if count > max_candidates:
        return {
            **base,
            "status": "search_limit",
            "message": (
                f"Search supports up to {max_candidates:,} candidate combos. Reduce the inventory."
            ),
        }
    candidates = [Combo(*items) for items in product(*groups)]
    return search_candidates(
        candidates,
        quantities,
        evidence,
        rules,
        preview=preview,
        limit=limit,
        max_nodes=max_nodes,
        warnings=warnings,
    )


def search_candidates(
    candidates,
    quantities,
    evidence,
    rules,
    *,
    preview,
    limit,
    max_nodes,
    warnings,
    validate=lineup_errors,
):
    """Same objective and stable exact traversal, with physical quantity accounting."""
    count = len(candidates)
    base = {
        "ruleset": rules.id,
        "rules_verified": rules.verified,
        "lineups": [],
        "warnings": warnings,
        "candidate_count": count,
    }
    supports = {
        key: len({row["event_id"] for row in rows}) for key, rows in evidence.eligible.items()
    }
    # Python's stable sort retains product/input order for identical normalized names,
    # exactly as in the frozen unrestricted optimizer.
    candidates.sort(
        key=lambda c: (-bool(supports.get(c.key, 0)), -supports.get(c.key, 0), c.sort_key)
    )
    scores = [(int(bool(supports.get(c.key, 0))), supports.get(c.key, 0)) for c in candidates]
    masks = [
        getattr(c, "exclusive_identities", frozenset(p.identity for p in c.parts))
        for c in candidates
    ]
    amounts = [Counter(p.id for p in c.parts) for c in candidates]
    winners = []
    work = 0

    def tick():
        nonlocal work
        work += 1
        if work > max_nodes:
            raise OverflowError

    def compatible(index, used, consumed):
        return used.isdisjoint(masks[index]) and all(
            consumed[pid] + count <= quantities.get(pid, 0) for pid, count in amounts[index].items()
        )

    def search(start, selected, used, consumed, score):
        tick()
        needed = 3 - len(selected)
        if not needed:
            if not validate(selected, quantities, rules, preview=preview):
                winners.append((score, selected))
                winners.sort(key=lambda row: (-row[0][0], -row[0][1]))
                del winners[limit:]
            return
        # This bound ignores conflicts between future candidates, but excludes
        # conflicts with already selected parts. It can only overestimate a deck.
        best = []
        for index in range(start, len(candidates)):
            tick()
            if compatible(index, used, consumed):
                best.append(scores[index])
                if len(best) == needed:
                    break
        if len(best) < needed:
            return
        optimistic = tuple(score[i] + sum(s[i] for s in best) for i in (0, 1))
        if len(winners) == limit and optimistic <= winners[-1][0]:
            return
        for index in range(start, len(candidates) - needed + 1):
            tick()
            optimistic = tuple(
                score[i] + sum(s[i] for s in scores[index : index + needed]) for i in (0, 1)
            )
            # Sorted nonnegative scores make this bound monotone. Later equal
            # scores lose the original depth-first traversal tie break.
            if len(winners) == limit and optimistic <= winners[-1][0]:
                break
            if compatible(index, used, consumed):
                value = scores[index]
                search(
                    index + 1,
                    [*selected, candidates[index]],
                    used | masks[index],
                    consumed + amounts[index],
                    (score[0] + value[0], score[1] + value[1]),
                )

    try:
        search(0, [], frozenset(), Counter(), (0, 0))
    except OverflowError:
        return {
            **base,
            "status": "search_limit",
            "message": "Search limit reached. Reduce the inventory.",
        }
    decks = []
    for score, combos in winners:
        decks.append(
            {
                "reported_combos": score[0],
                "event_support": score[1],
                "combos": [
                    {
                        "label": c.label,
                        "part_ids": list(c.key),
                        "events": evidence.eligible.get(c.key, []),
                        "broader_events": evidence.broader.get(c.key, []),
                        "event_support": supports.get(c.key, 0),
                        "evidence_status": "reported"
                        if supports.get(c.key, 0)
                        else "unreported_in_scope",
                        **({"components": c.components} if hasattr(c, "components") else {}),
                    }
                    for c in combos
                ],
            }
        )
    return {
        **base,
        "status": ("ok" if rules.verified else "provisional")
        if decks
        else "insufficient_inventory",
        "lineups": decks,
        "message": (
            "Ranked by reported-combo coverage, then distinct-event support. "
            "Equal scores use a stable ordering; they do not imply a performance difference."
            if decks
            else "No legal three-Bey deck can be built from the supported owned components."
        ),
        "search_space": {
            "strategy": "exact_full_candidates",
            "full_candidates": count,
            "searched_candidates": count,
            "search_work": work,
        },
    }
