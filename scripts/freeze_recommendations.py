"""Emit an apply_patch payload freezing public derived evidence, never inventory quantities."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from app.db import Event, make_session_factory
from app.domain.models import RULESET
from app.repository import load_evidence, parts_list


def main():
    base = Path("data/local")
    prior = json.loads((base / "factored-fresh-predictions.json").read_text())
    entries = {tuple(r["key"]): list(r["rows"]) for r in prior["training_evidence"]}
    with make_session_factory()() as session:
        events = {e.id: e for e in session.scalars(select(Event))}
        catalog = parts_list(session)
        for key, rows in load_evidence(session).eligible.items():
            for row in rows:
                if events[row["event_id"]].source == "ai-athlete-cup":
                    entries.setdefault(key, []).append(row)
    ids = {r["event_id"] for rows in entries.values() for r in rows}
    ids.update(e.id for e in events.values() if e.source == "ai-athlete-cup")
    assert len(ids) == 28
    assert all(events[i].occurred_at.date().isoformat() < "2026-12-12" for i in ids)

    def identity(i):
        e = events[i]
        return f"{e.source}:{e.wbo_event_id if e.source == 'wbo' else e.local_id}"

    files = [
        "app/domain/core_scoring.py",
        "app/domain/ranking.py",
        "app/domain/rules.py",
        "app/domain/models.py",
        "app/domain/evaluation.py",
        "app/imports/snapshot.py",
        "data/verified_stages.json",
        "data/verified_organizers.json",
    ]
    private = [
        "frozen-inventory-profiles.json",
        "ai-athlete-normalized.json",
        "ai-athlete-profile-results.json",
        "factored-fresh-predictions.json",
    ]

    def hashes(paths):
        return {str(p): hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths}

    data = {
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "production_default": "current_exact",
        "ruleset": RULESET.id,
        "training_cutoff_utc": "2026-12-12T00:00:00Z",
        "training_events_stored": 28,
        "training_events_with_conventional_evidence": 27,
        "rankers": {
            "current_exact": {
                "objective": ["reported_combo_count", "distinct_event_support"],
                "candidates": "all supported conventional builds",
            },
            "blade_bit": {
                "objective": "sum of blade/bit shares over distinct exact-combo/event entries",
                "candidates": "all supported conventional builds",
            },
            "fixed_blend": {
                "k": 3,
                "weight": "n_exact / (n_exact + 3)",
                "prior": "blade_bit_share * global_ratchet_share",
                "objective": "sum of weight*exact_share + (1-weight)*prior",
                "candidates": "training-reported supported conventional builds only",
            },
        },
        "search": {
            "candidate_cap": 5000,
            "max_nodes": 200000,
            "deck_size": 3,
            "limit": 1,
            "ties": "stable normalized part names",
            "top_k_pruning": False,
        },
        "integrated_builds_recommendable": False,
        "profiles": [
            "owner",
            "training_top_4",
            "training_top_8",
            "training_top_12",
            "broad_catalog",
        ],
        "code_and_registry_sha256": hashes(files),
        "local_private_artifact_sha256": hashes([base / p for p in private]),
        "catalog": [
            [
                p.id,
                p.kind,
                p.name,
                p.configuration,
                p.duplicate_group,
                p.catalog_name,
                p.catalog_available,
            ]
            for p in catalog
        ],
        "events": [
            {
                "identity": identity(i),
                "date": events[i].occurred_at.isoformat(),
                "url": events[i].source_url,
                "raw": events[i].raw if events[i].source == "ai-athlete-cup" else {},
            }
            for i in sorted(ids)
        ],
        "eligible_training_entries": [
            {"parts": key, "events": sorted({identity(r["event_id"]) for r in rows})}
            for key, rows in sorted(entries.items())
        ],
    }
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    print(
        "*** Begin Patch\n*** Add File: data/frozen/recommendations-2026-12-17.json\n"
        + "".join("+" + line + "\n" for line in text.splitlines())
        + "*** End Patch"
    )


if __name__ == "__main__":
    main()
