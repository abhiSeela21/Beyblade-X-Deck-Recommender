"""Exercise hosted HTTP on a disposable, loopback-only Docker network.

Run from the checkout after building the hosted target. Only the web container
is constrained. The database and load generator share its loopback interface.
"""

import json
import os
import statistics
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "deck-scout-load:local"
PROJECT = "deck-scout-fixture"
ORIGIN = "https://deck-scout.example"
DATABASE = "postgresql+psycopg://{}@127.0.0.1:5432/postgres"
GUEST = "/api/guest/"
ACCOUNT = "/api/account/"


def docker(*args):
    return subprocess.run(
        ["rtk", "proxy", "docker", *args], cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


def run():
    suffix = uuid4().hex[:12]
    pg, web = f"scout-load-db-{suffix}", f"scout-load-web-{suffix}"
    python = ["--entrypoint", ".venv/bin/python", IMAGE, "/app/load.py"]
    shared = [
        "--rm",
        "--network",
        f"container:{pg}",
        "-v",
        f"{Path(__file__).resolve()}:/app/load.py:ro",
        "-v",
        f"{ROOT}/scripts/hosted_session_admin.py:/app/hosted_session_admin.py:ro",
    ]
    print("Image", docker("image", "inspect", IMAGE, "--format", "{{.Id}}"), flush=True)
    docker(
        "run",
        "-d",
        "--rm",
        "--network",
        "none",
        "--name",
        pg,
        "--tmpfs",
        "/var/lib/postgresql/data",
        "-e",
        "POSTGRES_HOST_AUTH_METHOD=trust",
        "postgres:17-alpine",
        "postgres",
        "-c",
        "listen_addresses=127.0.0.1",
    )
    try:
        for _ in range(30):
            probe = subprocess.run(
                [
                    "rtk",
                    "proxy",
                    "docker",
                    "exec",
                    pg,
                    "pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "postgres",
                ],
                capture_output=True,
            )
            if probe.returncode == 0:
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("Scratch PostgreSQL did not start.")
        print(docker("exec", pg, "postgres", "--version"), flush=True)
        print(
            docker(
                "run",
                *shared,
                "-v",
                f"{ROOT}/migrations:/app/migrations:ro",
                "-v",
                f"{ROOT}/alembic.ini:/app/alembic.ini:ro",
                "-v",
                f"{ROOT}/scripts/hosted_runtime_grants.sql:/app/grants.sql:ro",
                *python,
                "seed",
            ),
            flush=True,
        )
        started = time.time()
        docker(
            "run",
            "-d",
            *shared[1:],
            "--name",
            web,
            "--cpus",
            "0.1",
            "--memory",
            "512m",
            "--memory-swap",
            "512m",
            *python,
            "serve",
        )
        try:
            print(
                docker(
                    "exec",
                    web,
                    "cat",
                    "/sys/fs/cgroup/cpu.max",
                    "/sys/fs/cgroup/memory.max",
                    "/sys/fs/cgroup/memory.swap.max",
                ),
                flush=True,
            )
            subprocess.run(
                [
                    "rtk",
                    "proxy",
                    "docker",
                    "run",
                    *shared,
                    "--pid",
                    f"container:{web}",
                    *python,
                    "client",
                    str(started),
                ],
                cwd=ROOT,
                check=True,
            )
            print(
                docker(
                    "exec",
                    web,
                    "cat",
                    "/sys/fs/cgroup/cpu.stat",
                    "/sys/fs/cgroup/memory.peak",
                    "/sys/fs/cgroup/memory.events",
                )
            )
        except subprocess.CalledProcessError:
            print(docker("inspect", web, "--format", "{{.State.Status}} {{.State.OOMKilled}}"))
            subprocess.run(["rtk", "proxy", "docker", "logs", web], check=True)
            raise
        finally:
            docker("rm", "-f", web)
    finally:
        docker("stop", pg)


def seed():
    import psycopg
    from alembic import command
    from alembic.config import Config

    from app.db import HostedProject, make_session_factory
    from app.imports.snapshot import Snapshot, write_snapshot

    with psycopg.connect(
        host="127.0.0.1", user="postgres", dbname="postgres", autocommit=True
    ) as db:
        db.execute("CREATE ROLE deck_scout_runtime LOGIN")
    os.environ["DATABASE_URL"] = DATABASE.format("postgres")
    command.upgrade(Config("alembic.ini"), "head")
    parts = []
    for kind, size in (
        ("blade", 75),
        ("ratchet", 75),
        ("bit", 75),
        ("lockChip", 3),
        ("assistBlade", 3),
        ("overBlade", 2),
    ):
        for number in range(1, size + 1):
            name = f"Fixture {kind} {number:02}"
            raw = {"Name": name, "Lifecycle": "available"}
            if kind == "lockChip":
                raw["LockChipClass"] = "standard"
            parts.append({"kind": kind, "name": name, "external_id": number, "raw": raw})
    for number, system in enumerate(("CX", "CXE", "BX"), 76):
        name = f"Fixture blade {number}"
        parts.append(
            {
                "kind": "blade",
                "name": name,
                "external_id": number,
                "raw": {
                    "Name": name,
                    "Lifecycle": "available",
                    "System": system,
                    "RatchetIntegrated": system == "BX",
                },
            }
        )
    events = []
    for event in range(58):
        url = f"https://worldbeyblade.org/fixture/{event}"
        reports = []
        for row in range(9):
            index = (event * 9 + row) % 100
            number = index % 12 + 1
            reports.append(
                {
                    "source_row_id": str(row),
                    "placement": row // 3 + 1,
                    "finals": True,
                    "parts": {
                        "blade": number,
                        "ratchet": (number + index // 12) % 12 + 1,
                        "bit": number,
                    },
                }
            )
        events.append(
            {
                "local_id": str(event),
                "title": f"Synthetic event {event}",
                "occurred_at": "2026-12-01T12:00:00Z",
                "source_url": url,
                "configuration_source_url": url,
                "finals_battle_type": 1,
                "combo_status": "available",
                "observations": reports,
            }
        )
    snapshot = Snapshot(
        source="wbo",
        synthetic=True,
        captured_at="2026-12-02T12:00:00Z",
        verification_note="Synthetic load fixture",
        reuse_basis="Locally generated test data",
        parts=parts,
        events=events,
    )
    with make_session_factory().begin() as session:
        print(write_snapshot(session, snapshot))
        session.add(HostedProject(project_id=PROJECT, registration_open=True))
    with psycopg.connect(
        host="127.0.0.1", user="postgres", dbname="postgres", autocommit=True
    ) as db:
        db.execute(Path("grants.sql").read_text())


def fixture_engine(url):
    from sqlalchemy import event
    from sqlalchemy.engine import make_url

    from app import hosted

    hosted.pooled_database_url = make_url
    engine = hosted.create_hosted_engine(url)

    @event.listens_for(engine, "do_connect")
    def local_connection(dialect, record, args, options):
        options.update(channel_binding="disable", sslmode="disable")

    return engine


def serve():
    import uvicorn

    from app import hosted

    # The isolated fixture has no TLS or external identity provider. Use the real
    # hosted engine, pool, statement limits and exchange with synthetic claims.
    fixture = Path("/tmp/fixture.json")
    fixture.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": PROJECT,
                "client_email": "fixture@example.test",
                "private_key": "synthetic",
            }
        )
    )
    os.environ.update(
        DATABASE_URL=DATABASE.format("deck_scout_runtime"),
        FIREBASE_PROJECT_ID=PROJECT,
        FIREBASE_ADMIN_CREDENTIALS_FILE=str(fixture),
        DECK_SCOUT_PUBLIC_ORIGIN=ORIGIN,
        DECK_SCOUT_SUPPORT_EMAIL="support@example.test",
        DECK_SCOUT_TRUSTED_PROXIES="127.0.0.1/32",
    )

    def claims(uid):
        now = int(time.time())
        return {
            "aud": PROJECT,
            "iss": f"https://securetoken.google.com/{PROJECT}",
            "uid": uid,
            "sub": uid,
            "auth_time": now,
            "iat": now,
            "exp": now + 3600,
            "firebase": {"sign_in_provider": "google.com"},
        }

    from contextlib import contextmanager

    @contextmanager
    def synthetic_login(settings):
        yield claims

    hosted.firebase_verifier = synthetic_login
    engine = fixture_engine(os.environ["DATABASE_URL"])
    hosted.create_hosted_engine = lambda url: engine
    app = hosted.create_hosted_app()
    uvicorn.run(app, host="127.0.0.1", port=10000, proxy_headers=False, access_log=False)


def process_stats():
    stat = Path("/proc/1/stat").read_text().split()
    cpu = (int(stat[13]) + int(stat[14])) / os.sysconf("SC_CLK_TCK")
    peak = next(
        line
        for line in Path("/proc/1/status").read_text().splitlines()
        if line.startswith("VmHWM:")
    )
    return cpu, round(int(peak.split()[1]) / 1024, 1)


def timed(label, operation, count=1):
    cpu, _ = process_stats()
    durations = []
    for _ in range(count):
        start = time.monotonic()
        response = operation()
        durations.append(round((time.monotonic() - start) * 1000, 1))
        response.raise_for_status()
    end_cpu, peak = process_stats()
    print(
        json.dumps(
            {
                "case": label,
                "ms": durations,
                "median_ms": statistics.median(durations),
                "max_ms": max(durations),
                "cpu_seconds": round(end_cpu - cpu, 2),
                "peak_rss_mib": peak,
                "bytes": len(response.content),
            }
        ),
        flush=True,
    )
    return response.json()


def account(client, uid):
    from hosted_session_admin import issue_sign_in_approval

    from app.db import make_session_factory

    with make_session_factory(DATABASE.format("postgres")).begin() as session:
        code = issue_sign_in_approval(session, project_id=PROJECT, uid=uid)
    # Loopback HTTP carries the synthetic Secure cookies explicitly.
    challenge = client.post(ACCOUNT + "csrf", json={"code": code}).raise_for_status()
    response = client.post(
        ACCOUNT + "session",
        headers={
            "X-CSRF-Token": challenge.json()["csrf_token"],
            "Cookie": challenge.headers["set-cookie"].split(";")[0],
        },
        json={"id_token": uid},
    ).raise_for_status()
    login = response.json()
    client.headers.update(
        {
            "X-Account-ID": login["username"],
            "X-CSRF-Token": login["csrf_token"],
            "Cookie": response.headers.get_list("set-cookie")[-1].split(";")[0],
        }
    )


def concurrent_edits(first, second, ids):
    path = ACCOUNT + "inventory"
    with ThreadPoolExecutor(max_workers=2) as pool:
        for same in (False, True):
            current = first.get(path).json()
            versions = {row["part_id"]: row["version"] for row in current["rows"]}
            targets = [ids[0], ids[0] if same else ids[1]]
            start = time.monotonic()
            jobs = [
                pool.submit(
                    client.patch,
                    f"{path}/{pid}",
                    json={"row_version": versions.get(pid, 0), "quantity": value},
                )
                for client, pid, value in zip(
                    (first, second), targets, (5, 6) if same else (3, 4), strict=True
                )
            ]
            responses = [job.result() for job in jobs]
            codes = sorted(r.status_code for r in responses)
            assert codes == ([200, 409] if same else [200, 200]), codes
            saved = second.get(path).json()
            assert saved["version"] == current["version"] + (1 if same else 2)
            quantities = {row["part_id"]: row["quantity"] for row in saved["rows"]}
            assert quantities[ids[1]] == 4 and quantities[ids[0]] in ({5, 6} if same else {3})
            print(
                "writes",
                "same" if same else "independent",
                codes,
                round((time.monotonic() - start) * 1000, 1),
                "ms",
                flush=True,
            )


def verify(client, payload, result):
    if result["status"] == "search_limit":
        assert not result["lineups"]
        return
    assert result["status"] == "ok" and len(result["lineups"]) == 3, result["message"]
    owned = Counter({item["part_id"]: item["quantity"] for item in payload["inventory"]})
    for lineup in result["lineups"]:
        combos = [combo["part_ids"] for combo in lineup["combos"]]
        assert len(combos) == 3 and Counter(pid for combo in combos for pid in combo) <= owned
        checked = client.post(GUEST + "validate", json={**payload, "combos": combos})
        assert checked.raise_for_status().json()["legal"] is True


def wait_for_optimizer():
    """Observe the scratch database so the second request overlaps real work."""
    import psycopg

    from app.hosted_traffic import LOCK_NAMESPACE

    with psycopg.connect(
        host="127.0.0.1", user="deck_scout_runtime", dbname="postgres", autocommit=True
    ) as connection:
        for _ in range(200):
            locked = connection.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory' "
                "AND classid = %s AND objid = 0 AND granted)",
                (LOCK_NAMESPACE,),
            ).fetchone()[0]
            if locked:
                return
            time.sleep(0.05)
    raise RuntimeError("Optimizer lock was never observed.")


def client(started):
    import httpx

    options = {
        "base_url": "http://127.0.0.1:10000",
        "timeout": 90,
        "headers": {"Host": "deck-scout.example", "Origin": ORIGIN, "X-Forwarded-Proto": "https"},
    }
    with httpx.Client(**options) as first, httpx.Client(**options) as second:
        first.headers["X-Forwarded-For"] = "192.0.2.1"
        second.headers["X-Forwarded-For"] = "192.0.2.2"
        for _ in range(1800):
            try:
                first.get("/health").raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Hosted server did not start.")
        print("cold_start_ms", round((time.time() - started) * 1000, 1), flush=True)
        parts = timed("first catalog", lambda: first.get(GUEST + "parts"))["parts"]
        assert len(parts) == 236
        timed("Explorer", lambda: first.get("/api/meta/blades"), 10)
        csv = "Item,Type,Qty\n" + "\n".join(f"{p['name']},{p['kind']},1" for p in parts[:36])
        timed("CSV", lambda: first.post(GUEST + "csv-preview", json={"csv_text": csv}), 3)
        account(first, "fixture-owner")
        account(second, "fixture-owner")
        concurrent_edits(first, second, [p["id"] for p in parts[:2]])
        backup = timed("export", lambda: first.get(ACCOUNT + "inventory/export"), 3)
        timed("preview", lambda: first.post(ACCOUNT + "inventory/preview", json=backup), 3)
        groups = {
            kind: sorted(p["id"] for p in parts if p["kind"] == kind)
            for kind in ("blade", "ratchet", "bit")
        }

        def inventory(start, size, mixed=False):
            selected = [pid for group in groups.values() for pid in group[start : start + size]]
            if mixed:
                selected.extend(p["id"] for p in parts if p["kind"] not in groups)
                selected.extend(groups["blade"][75:])
            return {"inventory": [{"part_id": pid, "quantity": 1} for pid in selected]}

        for label, payload, count, device, expected in (
            ("realistic", inventory(0, 12), 2, first, "ok"),
            ("broad", inventory(0, 40), 2, first, "ok"),
            ("mixed", inventory(0, 12, True), 1, second, "ok"),
            ("sparse", inventory(12, 25), 1, first, "ok"),
            ("large sparse", inventory(12, 40), 1, first, "search_limit"),
            ("over ceiling", inventory(12, 63), 1, first, "search_limit"),
            ("near ceiling", inventory(12, 62), 1, first, "search_limit"),
            ("mixed ceiling", inventory(12, 25, True), 1, second, "search_limit"),
        ):
            if label == "sparse":
                time.sleep(61 - time.time() % 60)

            def recommend(device=device, payload=payload, expected=expected):
                response = device.post(GUEST + "recommendations", json=payload)
                assert response.raise_for_status().json()["status"] == expected
                return response

            result = timed(label, recommend, count)
            print(
                label,
                result["status"],
                result.get("candidate_count"),
                result.get("search_space"),
                flush=True,
            )
            verify(first, payload, result)
        time.sleep(61 - time.time() % 60)
        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = pool.submit(first.post, GUEST + "recommendations", json=inventory(12, 25))
            wait_for_optimizer()
            busy = second.post(GUEST + "recommendations/explain", json=inventory(0, 12))
            print("competing build", busy.status_code, busy.headers.get("retry-after"), flush=True)
            assert busy.status_code == 429 and busy.headers["retry-after"] == "3"
            timed("Explorer during build", lambda: second.get("/api/meta/blades"))
            verify(first, inventory(12, 25), pending.result().raise_for_status().json())
        result = timed(
            "recovery", lambda: first.post(GUEST + "recommendations", json=inventory(0, 40))
        )
        verify(first, inventory(0, 40), result)
        print("post-load health", first.get("/health").raise_for_status().json(), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif sys.argv[1] == "seed":
        seed()
    elif sys.argv[1] == "serve":
        serve()
    elif sys.argv[1] == "client":
        client(float(sys.argv[2]))
