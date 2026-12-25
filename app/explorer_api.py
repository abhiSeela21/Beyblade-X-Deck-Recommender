"""Read-only Explorer endpoints for desktop and hosted guests."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi import Path as PathParameter
from sqlalchemy.orm import Session

from app.blade_details_repository import blade_details
from app.combo_repository import combo_statistics, explorer_parts
from app.meta_repository import blade_statistics

ExplorerRole = Literal["blade", "ratchet", "bit", "lockChip", "overBlade", "assistBlade"]


def register_explorer(app: FastAPI, session_dependency):
    DbSession = Annotated[Session, Depends(session_dependency)]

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
