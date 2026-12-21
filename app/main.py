import logging
import uuid
from dataclasses import asdict, replace
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi import Path as PathParameter
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.accounts import account_router, authorize_write
from app.blade_details_repository import blade_details
from app.combo_repository import combo_statistics, explorer_parts
from app.db import Event, ImportRun, RecommendationRecord, make_session_factory
from app.domain.assemblies import (
    ASSEMBLY_DRAFT_RULESET,
    ASSEMBLY_RULESET,
    Build,
    deck_errors,
    part_issue,
)
from app.domain.assembly_ranking import recommend_assemblies
from app.domain.capacity import recommend_capacity
from app.domain.inventory import read_inventory
from app.domain.models import DRAFT_RULESET, RULESET, Combo, RecommendationRequest
from app.domain.rules import lineup_errors, unsupported_part
from app.meta_repository import blade_statistics
from app.repository import (
    application_parts,
    event_dict,
    event_observations,
    import_inventory,
    load_evidence,
    resolve_part,
)

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT.parent / "data" / "sample_inventory.csv"
logger = logging.getLogger(__name__)
RULESETS = {
    rules.id: rules for rules in (RULESET, DRAFT_RULESET, ASSEMBLY_RULESET, ASSEMBLY_DRAFT_RULESET)
}
ExplorerRole = Literal["blade", "ratchet", "bit", "lockChip", "overBlade", "assistBlade"]


class AppRecommendationRequest(RecommendationRequest):
    ruleset: str = ASSEMBLY_RULESET.id


def public_part(part):
    return {**asdict(part), "assembly_supported": part_issue(part, DRAFT_RULESET) is None}


class CsvRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_text: str = Field(max_length=100_000)


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recommendation_id: str = Field(min_length=1, max_length=40)


class ValidateRequest(AppRecommendationRequest):
    combos: list[list[int]] = Field(min_length=3, max_length=3)


def create_app(factory=None) -> FastAPI:
    app = FastAPI(title="Beyblade X Deck Scout", version="0.1.0")
    app.state.factory = factory or make_session_factory()
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    templates = Jinja2Templates(directory=ROOT / "templates")

    def session_dependency():
        with app.state.factory() as session:
            yield session

    DbSession = Annotated[Session, Depends(session_dependency)]
    app.include_router(account_router(session_dependency))

    @app.middleware("http")
    async def private_account_responses(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/account/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        # Never return connection URLs, database credentials, or raw SQL errors to the browser.
        logger.error("Database request failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content={"detail": "Database unavailable. Follow the local setup steps in the README."},
        )

    @app.get("/health")
    def health(session: DbSession):
        session.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/")
    def home(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "rules": asdict(ASSEMBLY_RULESET),
                "draft_rules": asdict(ASSEMBLY_DRAFT_RULESET),
            },
        )

    @app.get("/parts")
    def get_parts(session: DbSession):
        return {"parts": [public_part(part) for part in application_parts(session)]}

    @app.get("/api/meta/blades")
    def meta_blades(
        session: DbSession,
        window: Literal["1m", "3m", "6m", "12m", "all"] = "1m",
        dataset: Literal["eligible", "broader"] = "eligible",
        sort: Literal["share", "events", "first_place_count"] = "share",
    ):
        return blade_statistics(session, window=window, dataset=dataset, sort=sort)

    @app.get("/api/meta/blades/{part_id}")
    def meta_blade_details(
        session: DbSession,
        part_id: Annotated[int, PathParameter(ge=1)],
        window: Literal["1m", "3m", "6m", "12m", "all"] = "1m",
        dataset: Literal["eligible", "broader"] = "eligible",
        sort: Literal["share", "events", "first_place_count"] = "share",
    ):
        try:
            return blade_details(
                session, part_id=part_id, window=window, dataset=dataset, sort=sort
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/meta/combos")
    def meta_combos(
        session: DbSession,
        part_id: Annotated[int, Query(ge=1)],
        role: ExplorerRole = "blade",
        ratchet_id: Annotated[int | None, Query(ge=1)] = None,
        bit_id: Annotated[int | None, Query(ge=1)] = None,
        window: Literal["1m", "3m", "6m", "12m", "all"] = "1m",
        dataset: Literal["eligible", "broader"] = "eligible",
        sort: Literal["observations", "events"] = "observations",
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ):
        try:
            return combo_statistics(
                session,
                part_id=part_id,
                role=role,
                ratchet_id=ratchet_id,
                bit_id=bit_id,
                window=window,
                dataset=dataset,
                sort=sort,
                limit=limit,
                offset=offset,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/meta/parts")
    def meta_parts(
        session: DbSession,
        role: ExplorerRole = "blade",
        dataset: Literal["eligible", "broader"] = "eligible",
    ):
        return explorer_parts(session, role=role, dataset=dataset)

    @app.get("/evidence")
    def get_evidence(session: DbSession):
        evidence = asdict(load_evidence(session))
        # Tuple-keyed lookup tables stay internal; public evidence is in result/event routes.
        evidence.pop("eligible")
        evidence.pop("broader")
        latest = session.scalar(
            select(ImportRun)
            .where(ImportRun.endpoint != "inventory")
            .order_by(ImportRun.started_at.desc(), ImportRun.id.desc())
        )
        evidence["last_attempt_status"] = latest.status if latest else None
        return evidence

    @app.get("/inventory/sample")
    def sample_inventory(session: DbSession):
        rows = read_inventory(SAMPLE.read_text(encoding="utf-8"))
        quantities = []
        for row in rows:
            part = resolve_part(session, row.kind, row.name)
            if part:
                quantities.append({"part_id": part.id, "quantity": row.quantity})
        if len(quantities) != len(rows):
            raise HTTPException(409, "Sample catalog is missing. Run the seed-sample command.")
        return {"inventory": quantities}

    @app.post("/inventory/import")
    def upload_inventory(payload: CsvRequest, session: DbSession):
        try:
            rows = read_inventory(payload.csv_text)
            inventory = import_inventory(session, rows)
            session.commit()
        except ValueError as exc:
            session.rollback()
            raise HTTPException(422, str(exc)) from exc
        return {
            "inventory": inventory,
            "parts": [public_part(part) for part in application_parts(session)],
            "note": "Inventory labels and notes do not count as tournament evidence.",
        }

    def inventory_input(payload: RecommendationRequest, session: Session):
        all_parts = application_parts(session)
        known = {part.id for part in all_parts}
        ids = [entry.part_id for entry in payload.inventory]
        if len(set(ids)) != len(ids):
            raise HTTPException(422, "Each part may appear only once; set its quantity instead.")
        if set(ids) - known:
            raise HTTPException(422, "Inventory references an unknown part. Reload the catalog.")
        return all_parts, {entry.part_id: entry.quantity for entry in payload.inventory}

    @app.post("/recommendations")
    def recommendations(payload: AppRecommendationRequest, session: DbSession):
        return build_recommendations(payload, session, persist=True)

    @app.post("/api/account/recommendations", include_in_schema=False)
    def account_recommendations(
        payload: AppRecommendationRequest, request: Request, session: DbSession
    ):
        authorize_write(request, session)
        return build_recommendations(payload, session, persist=False)

    def build_recommendations(
        payload: AppRecommendationRequest, session: Session, *, persist: bool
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
        evidence = load_evidence(session, include_assemblies=extended)
        method = recommend_assemblies if extended else recommend_capacity
        result = method(all_parts, quantities, evidence, rules, preview=payload.allow_provisional)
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
        if persist:
            result["recommendation_id"] = str(uuid.uuid4())
            session.add(
                RecommendationRecord(
                    id=result["recommendation_id"],
                    inputs=payload.model_dump(),
                    output=result,
                )
            )
            session.commit()
        return result

    @app.get("/recommendations/{recommendation_id}")
    def saved_recommendation(recommendation_id: str, session: DbSession):
        row = session.get(RecommendationRecord, recommendation_id)
        if row is None:
            raise HTTPException(404, "Recommendation not found.")
        return row.output

    @app.post("/recommendations/explain")
    def explain(payload: ExplainRequest, session: DbSession):
        row = session.get(RecommendationRecord, payload.recommendation_id)
        if row is None:
            raise HTTPException(404, "Recommendation not found.")
        result = row.output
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
        citations = {
            event["event_id"]: event for combo in top["combos"] for event in combo["events"]
        }
        return {"method": "deterministic", "text": text, "citations": list(citations.values())}

    @app.post("/validate")
    def validate(payload: ValidateRequest, session: DbSession):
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

    @app.get("/tournaments")
    def tournaments(session: DbSession):
        return {
            "tournaments": [
                {**event_dict(event), "combo_status": event.combo_status}
                for event in session.scalars(select(Event).order_by(Event.occurred_at.desc()))
            ]
        }

    @app.get("/events")
    def evidence_browser(request: Request, session: DbSession):
        events = []
        for event in session.scalars(select(Event).order_by(Event.occurred_at.desc())):
            events.append(
                {
                    **event_dict(event),
                    "combo_status": event.combo_status,
                    "observations": event_observations(session, event),
                }
            )
        return templates.TemplateResponse(
            request=request, name="events.html", context={"events": events}
        )

    @app.get("/tournaments/{event_id}")
    def tournament(event_id: int, session: DbSession):
        event = session.get(Event, event_id)
        if event is None:
            raise HTTPException(404, "Tournament not found.")
        return {
            **event_dict(event),
            "combo_status": event.combo_status,
            "first_battle_type": event.first_battle_type,
            "finals_battle_type": event.finals_battle_type,
            "configuration_source_url": event.configuration_source_url,
            "observations": event_observations(session, event),
        }

    return app


app = create_app()
