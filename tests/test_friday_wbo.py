from datetime import UTC, timedelta

import httpx
import pytest

from app.wbo import friday
from app.wbo.client import WboClient
from scripts.friday_wbo import FIRST, WEEK, collect, due, job

CATALOG = {
    "Blades": [{"ID": 1, "Name": "Blade", "RatchetIntegrated": False, "Lifecycle": "available"}],
    "Bits": [{"ID": 1, "Name": "Bit", "Combined": False, "Lifecycle": "available"}],
    "Ratchets": [{"ID": 1, "Name": "Ratchet", "Simple": False, "Lifecycle": "available"}],
}
ROW = {
    "ID": 1,
    "First": True,
    "Finals": False,
    "Placement": 1,
    "Blade": {"ID": 1, "Name": "Blade"},
    "Ratchet": {"ID": 1, "Name": "Ratchet"},
    "Bit": {"ID": 1, "Name": "Bit"},
    "PlayerName": "Private",
    "PlayerID": 7,
}


def event(key, date="2026-12-12T15:00:00Z"):
    return {
        "ID": key + 10,
        "WBOEventID": key,
        "Title": f"Event {key}",
        "Format": 10,
        "EventTime": date,
        "EventTimezone": "America/Chicago",
        "MyBBLink": f"https://worldbeyblade.org/tournaments/{key}/",
    }


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(friday, "PAGE_SIZE", 1)
    events = [event(2, "2026-12-18T15:00:00Z"), event(1)]
    rows = {1: [], 2: [ROW]}
    calls = []
    notices = []
    failures = {}
    stages = tmp_path / "stages.json"
    friday.save(
        stages,
        {
            "1": {
                "event_title": "Event 1",
                "event_url": event(1)["MyBBLink"],
                "source_url": event(1)["MyBBLink"],
                "verified_on": "2026-12-16",
                "method": "Synthetic stage verification",
                "first_battle_type": 1,
                "first_stage_label": "3on3",
            }
        },
    )

    def handle(request):
        assert request.method == "GET"
        path = request.url.path
        calls.append(path)
        if path in failures:
            return httpx.Response(failures[path], headers={"Retry-After": "60"})
        if path == "/api/parts/x":
            return httpx.Response(200, json=CATALOG)
        if path == "/api/tournament/list":
            assert request.url.params["format"] == "10"
            page = int(request.url.params["page"])
            return httpx.Response(
                200,
                json={
                    "Page": page,
                    "TotalItems": len(events),
                    "TotalPages": len(events),
                    "ItemsPerPage": 1,
                    "Tournaments": events[page - 1 : page],
                },
            )
        key = int(path.split("/")[-1])
        return httpx.Response(
            200,
            json={
                "EventID": key,
                "TournamentTitle": f"Event {key}",
                "Combos": rows[key],
            },
        )

    def pull(now, send=lambda message: notices.append(message) or True):
        with WboClient(transport=httpx.MockTransport(handle), sleep=lambda _: None) as api:
            return collect(tmp_path, now, api, send, seed=tmp_path / "missing.json", stages=stages)

    return pull, events, rows, failures, calls, notices


def test_schedule_and_missed_fridays(source):
    pull, _, _, _, calls, notices = source
    assert job()["StartCalendarInterval"] == {"Weekday": 5, "Hour": 9, "Minute": 0}
    assert job()["RunAtLoad"]
    assert pull(FIRST - timedelta(seconds=1)) is None
    assert calls == []
    assert due(FIRST + 12 * WEEK, None).astimezone(UTC).hour == 14
    result = pull(FIRST + 3 * WEEK + timedelta(days=2))
    assert result["catch_up"] and result["missed"] == 3
    assert result["first_due"] == FIRST.isoformat()
    assert result["status"] == "complete" and len(notices) == 1
    count = len(calls)
    assert pull(FIRST + 3 * WEEK + timedelta(days=3)) is None
    assert len(calls) == count


def test_late_report_and_correction_replay(tmp_path, source):
    pull, _, rows, _, calls, _ = source
    first = pull(FIRST)
    assert first["reports"]["2"]["lane"] == "evaluation"
    assert "unverified_stage" in first["reports"]["2"]["holds"]
    rows[1] = [ROW, {**ROW, "ID": 2}]
    late = pull(FIRST + WEEK)
    assert late["reports"]["1"]["status"] == "new"
    assert not late["reports"]["1"]["holds"]
    rows[1] = [{**ROW, "Placement": 2}]
    corrected = pull(FIRST + 2 * WEEK)
    assert corrected["reports"]["1"]["status"] == "correction"
    assert "destructive_correction" in corrected["reports"]["1"]["holds"]
    candidates = list((tmp_path / "review").rglob("*.json"))
    assert len(candidates) == 4
    replay = pull(FIRST + 3 * WEEK)
    assert all(row["status"] == "unchanged" for row in replay["reports"].values())
    assert len(list((tmp_path / "review").rglob("*.json"))) == len(candidates)
    assert calls.count("/api/tournament/winning-combos/1") == 4
    assert all("Private" not in path.read_text() for path in (tmp_path / "raw").glob("*.json"))


def test_resume_after_rate_limit(tmp_path, source):
    pull, _, _, failures, calls, notices = source
    path = "/api/tournament/winning-combos/1"
    failures[path] = 429
    failed = pull(FIRST)
    assert failed["status"] == "failed" and failed["failed_event"] == 1
    assert not failed["last_success"] and len(notices) == 1
    assert calls.count(path) == 1
    failures.clear()
    resumed = pull(FIRST + timedelta(hours=1))
    assert resumed["status"] == "complete"
    assert calls.count("/api/tournament/winning-combos/2") == 1
    assert calls.count("/api/tournament/list") == 4
    assert len(list((tmp_path / "receipts").glob("*.json"))) == 2


def test_404_keeps_prior_evidence(tmp_path, source):
    pull, _, _, failures, _, _ = source
    pull(FIRST)
    prior = friday.read(tmp_path / "latest/2.json")
    failures["/api/tournament/winning-combos/2"] = 404
    result = pull(FIRST + WEEK)
    assert result["status"] == "partial"
    assert result["last_success"] == FIRST.date().isoformat()
    assert friday.read(tmp_path / "latest/2.json") == prior
    failures.clear()
    assert pull(FIRST + WEEK + timedelta(hours=1))["status"] == "complete"


def test_empty_correction_and_date_change_stay_reserved(source):
    pull, events, rows, _, _, _ = source
    pull(FIRST)
    events[0] = event(2)
    rows[2] = []
    result = pull(FIRST + WEEK)["reports"]["2"]
    assert result["lane"] == "evaluation"
    assert {"date_correction", "destructive_correction", "empty_report"} <= set(result["holds"])
    assert result["row_ids"] == ["1"]


def test_notification_failure_retains_receipt(tmp_path, source):
    pull, _, _, _, _, _ = source
    result = pull(FIRST, lambda message: False)
    assert not result["notification"]
    assert friday.read(next((tmp_path / "receipts").glob("*.json"))) == result


def test_inconsistent_pages_restart(source):
    pull, events, _, _, _, _ = source
    events[1] = events[0]
    assert pull(FIRST)["error"] == "ListingChanged"
    events[1] = event(1)
    assert pull(FIRST + timedelta(hours=1))["status"] == "complete"


@pytest.mark.parametrize(
    ("date", "lane"),
    [
        ("2026-12-17T23:00:00Z", "historical"),
        ("2026-12-18T01:00:00Z", "evaluation"),
        ("2026-12-31T23:00:00Z", "evaluation"),
        ("2027-01-01T15:00:00Z", "extension"),
        ("2026-12-17", "unclassified"),
    ],
)
def test_holds_and_reservation(source, date, lane):
    pull, events, rows, _, _, _ = source
    events[1] = event(1, date)
    rows[1] = [{**ROW, "Bit": {"ID": 99, "Name": "Unknown"}, "Ratchet": None}]
    result = pull(FIRST + 2 * WEEK)["reports"]["1"]
    assert result["lane"] == lane
    assert {"ambiguous_build", "missing_mapping"} <= set(result["holds"])
    if date in {"2026-12-18T01:00:00Z", "2026-12-17"}:
        assert "uncertain_date" in result["holds"]
