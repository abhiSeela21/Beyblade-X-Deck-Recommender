"""Inspect reviewed snapshots offline or verify a seed through the direct operator login."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from app.combo_repository import combo_statistics, complete_combo_descriptors, explorer_catalog
from app.db import Alias, Base, ComboRecord, Event, ImportRun, Observation, SourcePart, utcnow
from app.domain.assemblies import ASSEMBLY_RULESET, Build, build_errors, deck_errors
from app.domain.assembly_ranking import recommend_assemblies
from app.domain.models import normalize
from app.explorer_repository import combo_components_map, load_report_window
from app.imports.publish import (
    PublishError,
    acquire_publish_lock,
    check_not_reserved_date,
    check_stale_replay,
    evaluate_in_session,
    hosted_snapshot,
    latest_published_refresh,
    record_published_refresh,
)
from app.imports.review import review_snapshot
from app.imports.snapshot import Snapshot
from app.meta_repository import blade_statistics
from app.repository import application_parts, load_evidence, observation_eligible
from scripts.verify_neon_connectivity import open_neon_operator, require

SOURCES = ("wbo", "ai-athlete-cup")


class Seed(NamedTuple):
    catalog: dict
    mappings: dict
    aliases: set
    events: dict
    observations: dict


def read_sources(paths):
    snapshots, manifest = [], []
    for path in paths:
        content = path.read_bytes()
        require(len(content) <= 20_000_000, "Snapshot exceeds the importer size limit")
        snapshot = Snapshot.model_validate_json(content)
        require(not snapshot.synthetic, "Synthetic snapshots are restricted to the scratch runner")
        snapshots.append(snapshot)
        manifest.append(
            {
                "file": path.name,
                "source": snapshot.source,
                "sha256": sha256(content).hexdigest(),
                "mappings": len(snapshot.parts),
                "events": len(snapshot.events),
                "observations": sum(len(event.observations) for event in snapshot.events),
                "event_ids": [event.local_id for event in snapshot.events],
            }
        )
    return snapshots, manifest


def expected_seed(snapshots):
    require(tuple(s.source for s in snapshots) == SOURCES, "Expected WBO then Ai no Athlete Cup")
    snapshots = [hosted_snapshot(snapshot) for snapshot in snapshots]
    catalog = {(p.kind, normalize(p.name)): p for p in snapshots[0].parts}
    require(len(catalog) == len(snapshots[0].parts), "Duplicate physical catalog identities")
    mappings, aliases, events, observations = {}, set(), {}, {}
    for snapshot in snapshots:
        source = snapshot.source
        require(snapshot.events and snapshot.parts, f"Empty source: {source}")
        for part in snapshot.parts:
            identity = (part.kind, normalize(part.name))
            require(identity in catalog, f"Missing WBO catalog match: {identity}")
            require(
                part.configuration == catalog[identity].configuration,
                f"Conflicting part configuration: {identity}",
            )
            mappings[source, part.kind, str(part.external_id)] = identity
            for alias in {part.name, part.abbreviation, *part.aliases} - {None, ""}:
                aliases.add((identity, normalize(alias)))
        seen_wbo_ids = set()
        for event in snapshot.events:
            key = (source, event.local_id)
            require(
                event.format_code == 10
                and event.combo_status == "available"
                and event.configuration_source_url,
                f"Unreviewed or unavailable report: {key}",
            )
            if source == "wbo":
                require(event.wbo_event_id is not None, f"Missing WBO event ID: {key}")
                require(
                    event.wbo_event_id not in seen_wbo_ids,
                    f"Duplicate WBO event ID: {event.wbo_event_id}",
                )
                seen_wbo_ids.add(event.wbo_event_id)
            check_not_reserved_date(event.occurred_at, event.timezone, f"{source}:{event.local_id}")
            events[key] = event
            for row in event.observations:
                components = tuple(
                    sorted(
                        (role, mappings[source, role, str(external_id)][1])
                        for role, external_id in row.parts.items()
                    )
                )
                observations[*key, row.source_row_id] = (
                    row.placement,
                    row.first,
                    row.finals,
                    components,
                )
    return Seed(catalog, mappings, aliases, events, observations)


def verify_storage(session, expected):
    catalog, mappings, aliases, events, observations = expected
    records, descriptors = explorer_catalog(session)
    identities = {pid: (part.kind, part.normalized_name) for pid, part in records.items()}
    require(set(identities.values()) == catalog.keys(), "Physical catalog differs from WBO")
    for pid, part in records.items():
        source = catalog[identities[pid]]
        require(
            (part.name, part.configuration, part.metadata_json)
            == (source.name, source.configuration, source.raw),
            f"Catalog metadata mismatch: {identities[pid]}",
        )
    actual = {
        (row.source, row.kind, row.external_id): identities[row.part_id]
        for row in session.scalars(select(SourcePart))
    }
    require(actual == mappings, "Source-to-catalog mappings differ")
    actual_aliases = {
        (identities[row.part_id], row.normalized_name) for row in session.scalars(select(Alias))
    }
    require(actual_aliases == aliases, "Catalog aliases differ")
    stored = {(e.source, e.local_id): e for e in session.scalars(select(Event))}
    require(stored.keys() == events.keys(), "Event namespaces or source IDs differ")
    for key, event in events.items():
        require(
            all(
                getattr(stored[key], field) == value
                for field, value in event.model_dump(exclude={"observations"}).items()
            ),
            f"Event metadata or citations differ: {key}",
        )
    components = combo_components_map(session)
    complete = complete_combo_descriptors(components, records, descriptors)
    combos = {row.id for row in session.scalars(select(ComboRecord))}
    require(combos == complete.keys(), "Missing or incomplete physical assembly")
    builds = {
        cid: tuple(sorted((c["role"], identities[c["part_id"]][1]) for c in parts))
        for cid, parts in components.items()
    }
    require(
        len(builds) == len(set(builds.values()))
        and set(builds.values()) == {row[-1] for row in observations.values()},
        "Build identities differ from the reports",
    )
    actual_rows = {
        (e.source, e.local_id, row.source_row_id): (
            row.placement,
            row.first,
            row.finals,
            builds[row.combo_id],
        )
        for e, row in session.execute(select(Event, Observation).join(Observation))
    }
    require(actual_rows == observations, "Placements, stage flags or physical roles differ")
    for name in ("local_accounts", "local_sessions", "recommendations"):
        require(
            session.scalar(select(Base.metadata.tables[name]).limit(1)) is None,
            f"Unexpected private data in {name}",
        )
    return len(builds)


def verify_explorer(session, events):
    totals = {}
    for dataset in ("eligible", "broader"):
        expected = {
            (source, local_id, row.source_row_id)
            for (source, local_id), event in events.items()
            for row in event.observations
            if dataset == "broader" or observation_eligible(event, row)
        }
        report = load_report_window(session, window="all", dataset=dataset)
        meta = blade_statistics(session, window="all", dataset=dataset)
        require(len(report.observations) == len(expected), f"Report window differs: {dataset}")
        found = set()
        for blade in meta["blades"]:
            offset = 0
            while True:
                finder = combo_statistics(
                    session,
                    part_id=blade["part_id"],
                    window="all",
                    dataset=dataset,
                    limit=100,
                    offset=offset,
                )
                require(
                    finder["denominator_observations"] == blade["observation_count"],
                    "Combo Finder and Blade Meta disagree",
                )
                for combo in finder["combos"]:
                    for citation in combo["events"]:
                        key = citation["source"], citation["source_event_id"]
                        event = events[key]
                        require(
                            (citation["url"], citation["stage_source_url"], citation["event_date"])
                            == (
                                event.source_url,
                                event.configuration_source_url,
                                event.occurred_at.astimezone(ZoneInfo(event.timezone))
                                .date()
                                .isoformat(),
                            ),
                            f"Explorer citation mismatch: {key}",
                        )
                        for row in citation["observations"]:
                            identity = (*key, row["source_row_id"])
                            require(identity not in found, f"Repeated Explorer row: {identity}")
                            found.add(identity)
                if not finder["has_more"]:
                    break
                offset += finder["limit"]
        require(found == expected, f"Explorer row coverage differs: {dataset}")
        event_count = len({row[:2] for row in expected})
        require(
            meta["distinct_events"] == event_count
            and meta["denominator_observations"] == len(expected)
            and sum(b["observation_count"] for b in meta["blades"]) == len(expected),
            f"Explorer totals differ: {dataset}",
        )
        totals[dataset] = {"events": event_count, "observations": len(expected)}
    return totals


def source_support(seed):
    support = defaultdict(set)
    for key, event in seed.events.items():
        for row in event.observations:
            if observation_eligible(event, row):
                components = seed.observations[*key, row.source_row_id][-1]
                support[components].add(key)
    return support


def verify_scores(lineup, deck, support, event_ids):
    scores = []
    for combo, build in zip(lineup["combos"], deck, strict=True):
        key = tuple(sorted((p.kind, normalize(p.name)) for p in build.parts))
        expected = support.get(key, set())
        actual = [event_ids[e["event_id"]] for e in combo["events"]]
        require(
            set(actual) == expected
            and len(actual) == len(expected)
            and combo["event_support"] == len(expected),
            f"Source event support differs for {combo['label']}",
        )
        scores.append(len(expected))
    require(
        lineup["reported_combos"] == sum(bool(score) for score in scores)
        and lineup["event_support"] == sum(scores),
        "Lineup score differs from the source reports",
    )


def recommendations(session, seed):
    support = source_support(seed)
    event_ids = {e.id: (e.source, e.local_id) for e in session.scalars(select(Event))}
    parts = application_parts(session)
    by_id = {p.id: p for p in parts}
    evidence = load_evidence(session, include_assemblies=True)
    builds = [Build(tuple(by_id[pid] for pid in key)) for key in sorted(evidence.eligible)]
    builds = [b for b in builds if not build_errors(b, ASSEMBLY_RULESET)]
    results = {}
    for profile in ("conventional", "mixed"):
        for trio in combinations(builds, 3):
            conventional = sum(
                all(p.configuration == "conventional" for p in b.parts) for b in trio
            )
            if conventional != (3 if profile == "conventional" else 2):
                continue
            owned = Counter(pid for b in trio for pid in b.key)
            if not deck_errors(trio, owned, ASSEMBLY_RULESET):
                break
        else:
            raise RuntimeError(f"No legal reported trio for {profile}")
        result = recommend_assemblies(parts, owned, evidence, ASSEMBLY_RULESET)
        require(result["status"] == "ok" and result["lineups"], f"Recommendation failed: {profile}")
        for lineup in result["lineups"]:
            deck = [Build(tuple(by_id[pid] for pid in c["part_ids"])) for c in lineup["combos"]]
            require(not deck_errors(deck, owned, ASSEMBLY_RULESET), f"Illegal deck: {profile}")
            verify_scores(lineup, deck, support, event_ids)
        require(result["lineups"][0]["reported_combos"] == 3, f"Missing support: {profile}")
        results[profile] = result["lineups"]
    return results


def verify_seed(session, snapshots):
    expected = expected_seed(snapshots)
    builds = verify_storage(session, expected)
    return {
        "physical_parts": len(expected.catalog),
        "source_mappings": len(expected.mappings),
        "aliases": len(expected.aliases),
        "builds": builds,
        "explorer": verify_explorer(session, expected.events),
        "lineups": recommendations(session, expected),
    }


def review_or_apply(factory, source, *, apply, allow_synthetic=False, snapshot_sha256=None):
    for event in source.events:
        check_not_reserved_date(
            event.occurred_at, event.timezone, f"{source.source}:{event.local_id}"
        )
    source = hosted_snapshot(source)
    preview = review_snapshot(factory, source, allow_synthetic=allow_synthetic)
    if not apply:
        return preview
    require(
        all(not e["removed_source_row_ids"] for e in preview["events"]),
        "The seed would remove existing rows",
    )
    require(
        all(
            row["assembly_status"] != "incomplete"
            for e in preview["events"]
            for row in e["observations"]
        ),
        "The seed contains incomplete assemblies",
    )
    digest = (
        snapshot_sha256
        or sha256(
            json.dumps(source.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        ).hexdigest()
    )
    with factory.begin() as session:
        run = ImportRun(
            endpoint="hosted-seed",
            parameters={"source": source.source, "snapshot_sha256": digest},
        )
        session.add(run)
        session.flush()
        run_id = run.id
    try:
        # Commit evidence, published refresh, and success audit under the publish writer lock.
        with factory.begin() as session:
            acquire_publish_lock(session)
            seeded = session.scalar(select(Event.id).where(Event.source == source.source).limit(1))
            counts, event_diffs, catalog_changes, _ = evaluate_in_session(session, source)
            _, is_replay = check_stale_replay(session, digest, event_diffs, catalog_changes)
            require(
                all(not e["removed_source_row_ids"] for e in event_diffs),
                "The seed would remove existing rows",
            )
            # A new batch of event IDs must not bypass review of shared catalog changes.
            if seeded is not None and (
                any(event["action"] != "unchanged" for event in event_diffs)
                or catalog_changes["added"]
                or catalog_changes["modified"]
            ):
                raise PublishError("Stale replay: use reviewed publishing for existing evidence.")
            if is_replay:
                latest = latest_published_refresh(session)
                assert latest is not None
                refresh_id = latest.id
                counts = {"parts_created": 0, "events_created": 0, "observations_created": 0}
            else:
                refresh, _ = record_published_refresh(
                    session, source=source.source, snapshot_sha256=digest
                )
                refresh_id = refresh.id
            run = session.get(ImportRun, run_id)
            run.status = "success"
            run.completed_at = utcnow()
            run.counts = counts
            run.parameters = {
                "schema_version": source.schema_version,
                "source": source.source,
                "captured_at": source.captured_at.isoformat(),
                "verification_note": source.verification_note,
                "reuse_basis": source.reuse_basis,
                "synthetic": source.synthetic,
                "snapshot_sha256": digest,
                "replay": is_replay,
                "refresh_id": refresh_id,
            }
        return {"run_id": run_id, **counts}
    except Exception as exc:
        with factory.begin() as session:
            run = session.get(ImportRun, run_id)
            run.status = "failed"
            run.completed_at = utcnow()
            run.error = str(exc)[:2000]
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path, nargs=2)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--verify", action="store_true", help="Read-only operator verification")
    actions.add_argument("--preflight", action="store_true", help="Check the empty operator target")
    actions.add_argument("--review", choices=SOURCES, help="Preview one source and roll back")
    actions.add_argument("--apply", choices=SOURCES, help="Apply one approved source")
    args = parser.parse_args()
    snapshots, manifest = read_sources(args.snapshots)
    expected_seed(snapshots)
    if not (args.preflight or args.verify or args.review or args.apply):
        print(json.dumps(manifest, indent=2))
        return
    factory = open_neon_operator("NEON_DIRECT_DATABASE_URL", empty=bool(args.preflight))
    try:
        if args.preflight:
            print("Direct operator, current schema and empty target verified.")
        elif args.verify:
            with factory() as session:
                session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
                print(json.dumps(verify_seed(session, snapshots), indent=2))
        elif args.review or args.apply:
            index = SOURCES.index(args.review or args.apply)
            source = snapshots[index]
            result = review_or_apply(
                factory,
                source,
                apply=bool(args.apply),
                snapshot_sha256=manifest[index]["sha256"],
            )
            print(json.dumps(result, indent=2))
    finally:
        factory.kw["bind"].dispose()


if __name__ == "__main__":
    main()
