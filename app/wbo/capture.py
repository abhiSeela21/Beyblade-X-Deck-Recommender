"""Small manual captures. Source records stay in ignored, private local storage."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.wbo.client import WboClient


def capture_page(
    root: Path,
    *,
    page: int = 1,
    per_page: int = 5,
    combo_limit: int = 1,
    search: str | None = None,
    client=None,
) -> Path:
    if page < 1 or not 1 <= per_page <= 50:
        raise ValueError("Use page >= 1 and a local page size between 1 and 50.")
    if not 1 <= combo_limit <= 5:
        raise ValueError("A manual capture fetches between one and five combo reports.")
    if search is not None and (not search.strip() or len(search) > 100):
        raise ValueError("Tournament title search needs 1–100 characters.")
    stamp = datetime.now(UTC)
    folder = root / stamp.strftime("capture-%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)

    def save(name, data):
        path = folder / name
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        temporary.replace(path)

    def capture(api):
        catalog = api.catalog()
        tournaments = api.tournaments(page=page, per_page=per_page, search=search, format_code=10)
        save("catalog.json", catalog.model_dump(by_alias=True))
        save("tournaments.json", tournaments.model_dump(by_alias=True))
        fetched = []
        failures = []
        for event in [event for event in tournaments.tournaments if event.format_code == 10][
            :combo_limit
        ]:
            try:
                combos = api.winning_combos(wbo_event_id=event.wbo_event_id)
                data = combos.model_dump(by_alias=True)
                for row in data["Combos"]:
                    row.pop("PlayerName", None)
                    row.pop("PlayerID", None)
                save(f"combos-{event.wbo_event_id}.json", data)
                fetched.append(event.wbo_event_id)
            except (ValueError, RuntimeError) as exc:
                # Record failures individually so a replay cannot mistake them for absent data.
                failures.append({"event_id": event.wbo_event_id, "error_type": type(exc).__name__})
        save(
            "manifest.json",
            {
                "schema_version": 1,
                "captured_at": stamp.isoformat(),
                "page": page,
                "per_page": per_page,
                "search": search,
                "format": 10,
                "fetched_event_ids": fetched,
                "failures": failures,
                "source": "https://leagues.worldbeyblade.org",
                "redistribution_permission": "unverified; local-only capture, do not commit",
            },
        )

    if client is not None:
        capture(client)
    else:
        with WboClient() as api:
            capture(api)
    return folder
