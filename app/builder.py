"""Stateless deck operations shared by desktop and guest routes."""

from dataclasses import asdict, replace

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy.orm import Session

from app.domain.assemblies import (
    ASSEMBLY_DRAFT_RULESET,
    ASSEMBLY_RULESET,
    Build,
    deck_errors,
    part_issue,
)
from app.domain.assembly_ranking import recommend_assemblies
from app.domain.capacity import recommend_capacity
from app.domain.large_search import MAX_CANDIDATES
from app.domain.models import DRAFT_RULESET, RULESET, Combo, RecommendationRequest
from app.domain.rules import lineup_errors, unsupported_part
from app.repository import application_parts, load_evidence

RULESETS = {
    rules.id: rules for rules in (RULESET, DRAFT_RULESET, ASSEMBLY_RULESET, ASSEMBLY_DRAFT_RULESET)
}


class AppRecommendationRequest(RecommendationRequest):
    ruleset: str = ASSEMBLY_RULESET.id


def public_part(part):
    return {**asdict(part), "assembly_supported": part_issue(part, DRAFT_RULESET) is None}


class ValidateRequest(AppRecommendationRequest):
    combos: list[list[int]] = Field(min_length=3, max_length=3)


def inventory_input(payload: RecommendationRequest, session: Session):
    all_parts = application_parts(session)
    known = {part.id for part in all_parts}
    ids = [entry.part_id for entry in payload.inventory]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Each part may appear only once; set its quantity instead.")
    if set(ids) - known:
        raise HTTPException(422, "Inventory references an unknown part. Reload the catalog.")
    return all_parts, {entry.part_id: entry.quantity for entry in payload.inventory}


def build_recommendations(
    payload: AppRecommendationRequest,
    session: Session,
    *,
    include_sync: bool = True,
    max_candidates: int = MAX_CANDIDATES,
):
    all_parts, quantities = inventory_input(payload, session)
    rules = RULESETS.get(payload.ruleset)
    if rules is None:
        return {
            "status": "unsupported_ruleset",
            "lineups": [],
            "message": "That ruleset is not supported.",
            "warnings": [],
        }
    extended = rules.id in {ASSEMBLY_RULESET.id, ASSEMBLY_DRAFT_RULESET.id}
    evidence = load_evidence(session, include_assemblies=extended, include_sync=include_sync)
    method = recommend_assemblies if extended else recommend_capacity
    result = method(
        all_parts,
        quantities,
        evidence,
        rules,
        preview=payload.allow_provisional,
        max_candidates=max_candidates,
    )
    result["rules_profile"] = asdict(rules)
    result["evidence"] = {
        "eligible_events": evidence.eligible_events,
        "broader_events": evidence.broader_events,
        "first_event": evidence.first_event,
        "last_event": evidence.last_event,
        "last_sync": evidence.last_sync,
        "coverage": evidence.coverage,
        "scope": "X reports with a source-confirmed 3on3 stage matching the observation flags",
    }
    result["scoring_version"] = "reported-coverage-then-distinct-events-v1"
    return result


def explain_recommendation(result):
    lineups = result["lineups"]
    if not lineups:
        return {"method": "deterministic", "text": result["message"], "citations": []}
    top = lineups[0]
    text = (
        f"The first lineup contains {top['reported_combos']} of 3 combos reported in the "
        f"eligible imported data, with {top['event_support']} total combo-event supports. "
        "The ranking first maximizes reported-combo coverage, then this support count. "
        "A shared event may support multiple combos; this is not a win rate or proof that "
        "the lineup appeared together. Unreported choices use a stable tie break, "
        "not an estimated performance advantage."
    )
    if not result["rules_verified"]:
        text += " This is a provisional preview, not a WBO legality result."
    citations = {event["event_id"]: event for combo in top["combos"] for event in combo["events"]}
    return {"method": "deterministic", "text": text, "citations": list(citations.values())}


def validate(payload: ValidateRequest, session: Session):
    all_parts, quantities = inventory_input(payload, session)
    rules = RULESETS.get(payload.ruleset)
    if rules is None:
        return {
            "status": "unsupported_ruleset",
            "legal": None,
            "errors": ["Unsupported ruleset."],
        }
    lookup = {part.id: part for part in all_parts}
    combos = []
    extended = rules.id in {ASSEMBLY_RULESET.id, ASSEMBLY_DRAFT_RULESET.id}
    for ids in payload.combos:
        if not 2 <= len(ids) <= 6 or any(part_id not in lookup for part_id in ids):
            raise HTTPException(422, "Each build needs 2–6 known physical component IDs.")
        try:
            if extended:
                combos.append(Build(tuple(lookup[part_id] for part_id in ids)))
            else:
                if len(ids) != 3:
                    raise ValueError("This legacy profile requires three-part builds.")
                combos.append(Combo(*(lookup[part_id] for part_id in ids)))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    validator = deck_errors if extended else lineup_errors
    errors = validator(combos, quantities, rules, preview=payload.allow_provisional)
    unsupported = rules.verified and any(
        (
            part_issue(part, replace(rules, banned_parts=()))
            if extended
            else unsupported_part(part, rules)
        )
        for combo in combos
        for part in combo.parts
    )
    status = "provisional"
    if rules.verified:
        status = "unsupported_configuration" if unsupported else "validated"
    return {
        "status": status,
        "legal": (not errors) if status == "validated" else None,
        "rules_profile": asdict(rules),
        "preview_valid": not errors,
        "errors": errors,
    }
