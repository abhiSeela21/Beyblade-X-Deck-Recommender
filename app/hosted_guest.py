"""Public catalog and stateless guest operations. Only shared evidence is queried."""

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.builder import (
    AppRecommendationRequest,
    ValidateRequest,
    build_recommendations,
    explain_recommendation,
    public_part,
    validate,
)
from app.domain.inventory import read_inventory
from app.explorer_api import register_explorer
from app.hosted_traffic import admit, reserve_optimizer
from app.repository import application_parts, load_evidence, preview_inventory

HOSTED_CANDIDATES = 16_384


class GuestCsv(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_text: str = Field(max_length=100_000)


def register_guest_routes(app: FastAPI):
    def shared_data(request: Request):
        with Session(request.app.state.database_engine) as session:
            yield session

    DbSession = Annotated[Session, Depends(shared_data)]
    register_explorer(app, shared_data)

    @app.get("/api/guest/parts")
    def parts(session: DbSession):
        return {"parts": [public_part(part) for part in application_parts(session)]}

    @app.get("/api/guest/evidence")
    def coverage(session: DbSession):
        evidence = load_evidence(session, include_sync=False)
        return {
            "eligible_events": evidence.eligible_events,
            "broader_events": evidence.broader_events,
            "first_event": evidence.first_event,
            "last_event": evidence.last_event,
            "coverage": evidence.coverage,
        }

    @app.post("/api/guest/csv-preview")
    def preview(payload: GuestCsv, session: DbSession, request: Request):
        admit(request, "csv")
        try:
            rows = read_inventory(payload.csv_text)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"rows": preview_inventory(session, rows)}

    @app.post("/api/guest/validate")
    def validate_lineup(payload: ValidateRequest, session: DbSession):
        return validate(payload, session)

    def build(payload, session, request):
        admit(request, "recommendations")
        reserve_optimizer(session)
        return build_recommendations(
            payload, session, include_sync=False, max_candidates=HOSTED_CANDIDATES
        )

    @app.post("/api/guest/recommendations")
    def recommendations(payload: AppRecommendationRequest, session: DbSession, request: Request):
        result = build(payload, session, request)
        result["explanation"] = explain_recommendation(result)
        return result

    @app.post("/api/guest/recommendations/explain")
    def explain(payload: AppRecommendationRequest, session: DbSession, request: Request):
        result = build(payload, session, request)
        return explain_recommendation(result)
