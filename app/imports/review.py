"""Preview a normalized tournament import using the same reconciliation as apply."""

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.combo_repository import complete_combo_descriptors, explorer_catalog
from app.db import Event, Observation
from app.explorer_repository import combo_components_map, event_local_date
from app.imports.snapshot import Snapshot, write_snapshot
from app.repository import observation_eligible


def review_snapshot(factory: sessionmaker, snapshot: Snapshot) -> dict:
    if snapshot.synthetic:
        raise ValueError("Synthetic evidence is allowed only in isolated tests.")

    event_query = (
        select(Event, Observation)
        .outerjoin(Observation, Event.id == Observation.event_id)
        .where(
            Event.source == snapshot.source,
            Event.local_id.in_([event.local_id for event in snapshot.events]),
        )
        .order_by(Event.local_id, Observation.source_row_id)
    )
    # Closing this session rolls back even when the exact import simulation succeeds.
    with factory() as session:
        prior_rows: dict[str, set[str]] = {}
        for event, row in session.execute(event_query):
            rows = prior_rows.setdefault(event.local_id, set())
            if row is not None:
                rows.add(row.source_row_id)

        counts = write_snapshot(session, snapshot)
        records, descriptors = explorer_catalog(session)
        components = combo_components_map(session)
        complete = complete_combo_descriptors(components, records, descriptors)
        events = {}
        for event, row in session.execute(event_query):
            if event.local_id not in events:
                events[event.local_id] = {
                    "local_id": event.local_id,
                    "wbo_event_id": event.wbo_event_id,
                    "title": event.title,
                    "event_date": event_local_date(event).isoformat(),
                    "timezone": event.timezone,
                    "source_url": event.source_url,
                    "stage_source_url": event.configuration_source_url,
                    "stage_verification": (event.raw or {}).get("_deck_scout_stage_verification"),
                    "first_battle_type": event.first_battle_type,
                    "finals_battle_type": event.finals_battle_type,
                    "combo_status": event.combo_status,
                    "observations": [],
                }
            if row is not None:
                build = complete.get(row.combo_id)
                events[event.local_id]["observations"].append(
                    {
                        "source_row_id": row.source_row_id,
                        "placement": row.placement,
                        "first": row.first,
                        "finals": row.finals,
                        "eligible_3on3_stage": observation_eligible(event, row),
                        "assembly_status": build["assembly_status"] if build else "incomplete",
                        "components": [
                            {"role": component["role"], "name": component["name"]}
                            for component in components[row.combo_id]
                        ],
                    }
                )
        for entry in snapshot.events:
            result = events[entry.local_id]
            result["incoming_status"] = entry.combo_status
            retained = {row["source_row_id"] for row in result["observations"]}
            result["removed_source_row_ids"] = sorted(
                prior_rows.get(entry.local_id, set()) - retained
            )

    return {
        "source": snapshot.source,
        "verification_note": snapshot.verification_note,
        "reuse_basis": snapshot.reuse_basis,
        "would_create": counts,
        "events": list(events.values()),
    }
