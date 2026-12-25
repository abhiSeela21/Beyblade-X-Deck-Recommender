"""Mac user job for local WBO review. No database, ranking or publication."""

import argparse
import fcntl
import os
import plistlib
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.wbo.client import WboClient, WboError
from app.wbo.friday import Sweep, read, save

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data/local/friday-wbo"
LABEL = "local.beybladex.friday"
CHICAGO = ZoneInfo("America/Chicago")
FIRST = datetime(2026, 12, 25, 9, tzinfo=CHICAGO)
WEEK = timedelta(days=7)
SEED = ROOT / "data/local/hosted-seed-03-3/wbo.json"
STAGES = ROOT / "data/verified_stages.json"


def due(now, last):
    local = now.astimezone(CHICAGO)
    if local < FIRST:
        return None
    target = FIRST + ((local.date() - FIRST.date()).days // 7) * WEEK
    if local < target:
        target -= WEEK
    return target if target >= FIRST and target.date().isoformat() > (last or "") else None


def job():
    return {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, "-m", "scripts.friday_wbo", "run"],
        "WorkingDirectory": str(ROOT),
        "RunAtLoad": True,
        "StartCalendarInterval": {"Weekday": 5, "Hour": 9, "Minute": 0},
        "StandardOutPath": str(DIRECTORY / "agent.log"),
        "StandardErrorPath": str(DIRECTORY / "agent.log"),
    }


def notify(message):
    return (
        subprocess.run(
            [
                "/usr/bin/osascript",
                "-e",
                "on run argv",
                "-e",
                'display notification (item 1 of argv) with title "Beyblade X • WBO"',
                "-e",
                "end run",
                message,
            ],
            capture_output=True,
            timeout=20,
            check=False,
        ).returncode
        == 0
    )


def summary(receipt):
    counts = Counter(item["status"] for item in receipt["reports"].values())
    held = sum(bool(item.get("holds")) for item in receipt["reports"].values())
    reserved = sum(
        item.get("lane") in {"evaluation", "extension"} for item in receipt["reports"].values()
    )
    failed = counts["invalid"] + counts["unavailable"]
    failed += len(receipt.get("missing_from_listing", []))
    failed += int("error" in receipt)
    return (
        f"{receipt['status']} • {receipt['missed']} missed Fridays • {counts['new']} new, "
        f"{counts['correction']} corrections, {held} held, {reserved} reserved, "
        f"{failed} failures. Last success {receipt['last_success'] or 'pending'}."
    )


def collect(root, now, api, send, seed=SEED, stages=STAGES):
    checkpoint = root / "checkpoint.json"
    with (root / "collector.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        state = read(checkpoint) or {}
        target = due(now, state.get("last_success"))
        if not target:
            return None
        previous = state.get("last_success")
        first_due = FIRST
        if previous:
            first_due = datetime.fromisoformat(previous).replace(tzinfo=CHICAGO) + WEEK
        slot = target.date().isoformat()
        receipt = {
            "started_at": now.isoformat(),
            "target": target.isoformat(),
            "first_due": first_due.isoformat(),
            "missed": (target.date() - first_due.date()).days // 7,
            "catch_up": now > target + timedelta(minutes=5),
            "last_success": previous,
            "status": "interrupted",
            "reports": {},
        }
        path = root / "receipts" / f"{now.astimezone(UTC):%Y%m%dT%H%M%S%fZ}.json"
        save(path, receipt)
        try:
            if seed == SEED and (not seed.is_file() or not stages.is_file()):
                raise FileNotFoundError("Missing WBO baseline or stage registry")
            Sweep(root, slot, now, seed, stages).run(api, receipt)
            if receipt["status"] == "complete":
                receipt["last_success"] = slot
                state.update(last_success=slot, completed_at=receipt["completed_at"])
            state.update(last_attempt=path.name, last_status=receipt["status"])
            save(checkpoint, state)
        except (OSError, ValueError, WboError) as exc:
            receipt.update(status="failed", error=type(exc).__name__)
            if isinstance(exc, WboError):
                receipt["reason"] = str(exc)
        finally:
            receipt["summary"] = summary(receipt)
            save(path, receipt)
            try:
                receipt["notification"] = send(receipt["summary"])
            except (OSError, subprocess.SubprocessError):
                receipt["notification"] = False
            save(path, receipt)
        return receipt


def install():
    if Path("/etc/localtime").resolve().parts[-2:] != ("America", "Chicago"):
        raise SystemExit("Mac calendar must match America/Chicago")
    path = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    with path.open("xb") as stream:
        plistlib.dump(job(), stream)
    subprocess.run(["/usr/bin/plutil", "-lint", str(path)], check=True)
    subprocess.run(["/bin/launchctl", "bootstrap", f"gui/{os.getuid()}", str(path)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "install", "test-notification"])
    args = parser.parse_args()
    os.umask(0o077)
    DIRECTORY.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.action == "install":
        install()
    elif args.action == "test-notification":
        sent = notify("Schedule test • Fridays at 9 a.m. Central. Local review only.")
        save(
            DIRECTORY / "notification-test.json",
            {"sent": sent, "at": datetime.now(UTC).isoformat()},
        )
        if not sent:
            raise SystemExit("Notification failed")
    else:
        with WboClient() as api:
            api.http.event_hooks["request"].append(lambda request: time.sleep(2))
            receipt = collect(DIRECTORY, datetime.now(CHICAGO), api, notify)
            if receipt:
                print(receipt["summary"])
                if receipt["status"] != "complete" or not receipt["notification"]:
                    raise SystemExit(1)


if __name__ == "__main__":
    main()
