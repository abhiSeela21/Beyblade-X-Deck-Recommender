"""Private, resumable WBO discovery. Every sweep revisits the entire X listing."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from app.imports.snapshot import Snapshot
from app.wbo.client import Catalog, TournamentPage, WboClient, WboError, WboNotFound
from app.wbo.review import RESERVED_START, catalog_index, review
from app.wbo.stages import parse_verifications

PAGE_SIZE = 50
MAX_PAGES = 50


def read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def save(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(encode(value))
    temporary.replace(path)


def baseline(seed: Path):
    """Compare against the reviewed local manifest without connecting to a database."""
    if not seed.exists():
        return {}
    snapshot = Snapshot.model_validate_json(seed.read_bytes())
    if snapshot.synthetic or snapshot.source != "wbo":
        raise ValueError("Expected a reviewed WBO baseline")
    return {
        event.wbo_event_id: {
            "local_id": event.local_id,
            "lane": "historical" if event.occurred_at.date() < RESERVED_START else "evaluation",
            "row_ids": [row.source_row_id for row in event.observations],
            "observations": sorted(
                (row.model_dump() for row in event.observations),
                key=lambda row: row["source_row_id"],
            ),
            "event_time": event.occurred_at,
            "title": event.title,
            "source_url": event.source_url,
            "timezone": event.timezone,
        }
        for event in snapshot.events
        if event.wbo_event_id
    }


class Sweep:
    def __init__(self, root: Path, slot: str, now: datetime, seed: Path, stages: Path):
        self.root = root
        self.folder = root / "sweeps" / slot
        self.now = now
        self.seed = baseline(seed)
        self.stages = parse_verifications(read(stages))
        self.raw = None

    def capture(self, data):
        # Retain source fields and row IDs, dropping player identifiers as in manual captures.
        if isinstance(data, dict) and isinstance(data.get("Combos"), list):
            players = {}
            for row in data["Combos"]:
                if isinstance(row, dict):
                    player = row.pop("PlayerID", None)
                    name = row.pop("PlayerName", None)
                    if player or name:
                        # Preserve grouping within this event without storing player identities.
                        identity = str(player or name)
                        row["_local_player"] = players.setdefault(identity, len(players) + 1)
        self.raw = digest(data)
        path = self.root / "raw" / f"{self.raw}.json"
        if not path.exists():
            save(path, data)

    def load_raw(self, key):
        data = read(self.root / "raw" / f"{key}.json")
        if digest(data) != key:
            raise ValueError("Corrupt capture")
        return data

    def discover(self, api: WboClient):
        catalog_file = self.folder / "catalog.json"
        if not catalog_file.exists():
            api.catalog()
            save(catalog_file, self.raw)
        index = catalog_index(Catalog.model_validate(self.load_raw(read(catalog_file))))
        events = {}
        local_ids = set()
        page_number = 1
        while True:
            path = self.folder / "pages" / f"{page_number}.json"
            if not path.exists():
                api.tournaments(page=page_number, per_page=PAGE_SIZE, format_code=10)
                save(path, self.raw)
            page = TournamentPage.model_validate(self.load_raw(read(path)))
            if page_number == 1:
                totals = page.total_pages, page.total_items
                if page.total_pages > MAX_PAGES:
                    raise WboError("Page budget exceeded")
            expected = min(PAGE_SIZE, page.total_items - (page_number - 1) * PAGE_SIZE)
            if (
                page.page != page_number
                or page.items_per_page != PAGE_SIZE
                or (page.total_pages, page.total_items) != totals
                or len(page.tournaments) != expected
            ):
                raise ListingChanged("Inconsistent listing")
            for event in page.tournaments:
                if (
                    event.format_code != 10
                    or event.wbo_event_id in events
                    or event.local_id in local_ids
                ):
                    raise ListingChanged("Duplicate or unexpected listing identity")
                events[event.wbo_event_id] = event
                local_ids.add(event.local_id)
            if page_number == page.total_pages:
                break
            page_number += 1
        if len(events) != totals[1]:
            raise ListingChanged("Incomplete listing")
        head = api.tournaments(page=1, per_page=PAGE_SIZE, format_code=10)
        first = self.load_raw(read(self.folder / "pages/1.json"))
        if head.model_dump(by_alias=True) != TournamentPage.model_validate(first).model_dump(
            by_alias=True
        ):
            raise ListingChanged("Listing changed during discovery")
        if not (self.folder / "discovery.json").exists():
            save(
                self.folder / "discovery.json",
                {
                    "at": self.now.isoformat(),
                    "pages": page_number,
                    "ids": list(events),
                    "event_times": [event.event_time for event in events.values()],
                    "head_check": self.raw,
                    "catalog": read(catalog_file),
                },
            )
        return events, index

    def record(self, event, report, index):
        key = str(event.wbo_event_id)
        latest = self.root / "latest" / f"{key}.json"
        previous = read(latest) or self.seed.get(event.wbo_event_id)
        candidate = review(event, report, index, self.stages, previous, self.now)
        revision = digest(candidate)
        if previous and previous.get("revision") == revision:
            return {"status": "unchanged", **previous, "raw": self.raw}
        if (
            previous
            and "revision" not in previous
            and candidate["lane"] == "historical"
            and not (set(candidate["holds"]) - {"unverified_stage"})
            and (
                previous["observations"] == candidate["observations"]
                and previous["local_id"] == candidate["local_id"]
                and previous["title"] == candidate["title"]
                and previous["source_url"] == candidate["source_url"]
                and previous["timezone"] == candidate["timezone"]
                and candidate["event_date"]
                and datetime.fromisoformat(event.event_time) == previous["event_time"]
            )
        ):
            return {"status": "reviewed_baseline", "lane": candidate["lane"], "raw": self.raw}
        row_ids = set(previous["row_ids"] if previous else [])
        row_ids.update(row["source_row_id"] for row in candidate["observations"])
        status = "correction" if previous and previous["row_ids"] else "new"
        if not report.combos and not row_ids:
            status = "empty"
        path = self.root / "review" / candidate["lane"] / key / f"{revision}.json"
        created = not path.exists()
        if created:
            save(
                path,
                {
                    **candidate,
                    "raw": self.raw,
                    "catalog": read(self.folder / "catalog.json"),
                    "captured_at": self.now.isoformat(),
                },
            )
        state = {
            "revision": revision,
            "lane": candidate["lane"],
            "holds": candidate["holds"],
            "row_ids": sorted(row_ids),
            "local_id": candidate["local_id"],
            "raw": self.raw,
        }
        save(latest, state)
        return {"status": status, "created": created, **state}

    def run(self, api: WboClient, receipt: dict):
        api.capture = self.capture
        try:
            events, index = self.discover(api)
        except ListingChanged:
            # Preserve the inconsistent pages for audit. Start fresh on the next attempt.
            self.folder.rename(
                self.folder.with_name(f"{self.folder.name}-drift-{datetime.now(UTC).timestamp()}")
            )
            raise
        receipt["listed"] = len(events)
        known = set(self.seed) | {int(p.stem) for p in (self.root / "latest").glob("*.json")}
        receipt["missing_from_listing"] = sorted(known - events.keys())
        for key, event in events.items():
            path = self.folder / "reports" / f"{key}.json"
            result = read(path)
            if result is None or result["status"] in {"unavailable", "invalid"}:
                self.raw = None
                try:
                    report = api.winning_combos(wbo_event_id=key)
                except WboNotFound:
                    result = {"status": "unavailable", "holds": ["unconfirmed_404"]}
                except ValueError:
                    result = {"status": "invalid", "holds": ["invalid_report"], "raw": self.raw}
                except WboError:
                    receipt["failed_event"] = key
                    raise
                else:
                    result = self.record(event, report, index)
                save(path, result)
            receipt["reports"][str(key)] = result
        receipt["status"] = (
            "partial"
            if (
                receipt["missing_from_listing"]
                or any(
                    result["status"] in {"unavailable", "invalid"}
                    for result in receipt["reports"].values()
                )
            )
            else "complete"
        )
        receipt["completed_at"] = datetime.now(UTC).isoformat()


class ListingChanged(WboError):
    pass
