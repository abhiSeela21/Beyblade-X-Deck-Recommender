"""Map observed source fields, without inventing 3on3 metadata or API IDs."""

import json
from pathlib import Path

from app.imports.snapshot import Snapshot
from app.wbo.client import Catalog, TournamentPage, WinningCombos
from app.wbo.stages import parse_verifications
from app.wbo.urls import event_source_url

PART_ARRAYS = {
    "Blades": "blade",
    "Ratchets": "ratchet",
    "Bits": "bit",
    "LockChips": "lockChip",
    "OverBlades": "overBlade",
    "AssistBlades": "assistBlade",
}
PART_ROLES = {
    "Blade": "blade",
    "Ratchet": "ratchet",
    "Bit": "bit",
    "LockChip": "lockChip",
    "OverBlade": "overBlade",
    "AssistBlade": "assistBlade",
}


def configuration(kind: str, raw: dict) -> str:
    if kind == "blade":
        if raw.get("RatchetIntegrated") is True:
            return "integrated"
        if str(raw.get("System", "")).startswith("CX"):
            return "modular"
        if raw.get("SimpleRatchetsOnly") is True:
            return "unknown"
        if raw.get("RatchetIntegrated") is not False:
            return "unknown"
        return "conventional"
    if kind == "bit":
        if raw.get("Combined") is True:
            return "combined"
        return "conventional" if raw.get("Combined") is False else "unknown"
    if kind == "ratchet":
        # Simple ratchets need a separately verified compatibility profile.
        return "conventional" if raw.get("Simple") is False else "unknown"
    return "modular"


def observations_from_report(data: WinningCombos) -> list[dict]:
    observations = []
    for combo in data.combos:
        source = combo.model_dump(by_alias=True)
        observations.append(
            {
                "source_row_id": str(combo.id),
                "placement": source.get("Placement"),
                "first": combo.first,
                "finals": combo.finals,
                "parts": {
                    kind: source[key]["ID"]
                    for key, kind in PART_ROLES.items()
                    if source.get(key) is not None
                },
            }
        )
    return observations


def snapshot_from_capture(
    folder: Path, *, reuse_basis: str, stages: dict | None = None
) -> Snapshot:
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    manifest = read("manifest.json")
    catalog = Catalog.model_validate(read("catalog.json")).model_dump(by_alias=True)
    page = TournamentPage.model_validate(read("tournaments.json"))
    verifications = parse_verifications(stages)
    parts = []
    for array, kind in PART_ARRAYS.items():
        for raw in catalog.get(array, []):
            parts.append(
                {
                    "kind": kind,
                    "external_id": raw["ID"],
                    "name": raw["Name"],
                    "abbreviation": raw.get("Abbreviation"),
                    "aliases": raw.get("Aliases", []),
                    "configuration": configuration(kind, raw),
                    "raw": raw,
                }
            )
    fetched = set(manifest["fetched_event_ids"])
    failed = {row["event_id"] for row in manifest["failures"]}
    events = []
    for row in page.tournaments:
        if row.format_code != 10:
            continue
        raw = row.model_dump(by_alias=True)
        observed = []
        state = "upstream_failure" if row.wbo_event_id in failed else "pending"
        if row.wbo_event_id in fetched:
            data = WinningCombos.model_validate(read(f"combos-{row.wbo_event_id}.json"))
            if data.event_id != row.wbo_event_id:
                raise ValueError(
                    "Captured report EventID does not match the tournament's WBOEventID."
                )
            state = "available" if data.combos else "absent"
            observed = observations_from_report(data)
        verification = verifications.get(row.wbo_event_id)
        stage = {}
        if verification:
            verification.match_event(row)
            stage = verification.model_dump(mode="json")
            raw["_deck_scout_stage_verification"] = stage
        events.append(
            {
                "local_id": str(row.local_id),
                "wbo_event_id": row.wbo_event_id,
                "title": row.title,
                "occurred_at": row.event_time,
                "timezone": raw.get("EventTimezone") or "UTC",
                "format_code": row.format_code,
                "source_url": event_source_url(raw.get("MyBBLink"), row.wbo_event_id),
                "first_battle_type": stage.get("first_battle_type"),
                "finals_battle_type": stage.get("finals_battle_type"),
                "configuration_source_url": stage.get("source_url"),
                "combo_status": state,
                "observations": observed,
                "raw": raw,
            }
        )
    return Snapshot.model_validate(
        {
            "schema_version": 1,
            "source": "wbo",
            "captured_at": manifest["captured_at"],
            "verification_note": (
                "Captured from the live public WBO API. Part IDs and source row IDs retained. "
                "Battle configurations remain unknown unless a source-reviewed "
                "stage mapping is supplied."
            ),
            "reuse_basis": reuse_basis,
            "synthetic": False,
            "parts": parts,
            "events": events,
        }
    )
