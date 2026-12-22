"""Manage the local Deck Scout HTTPS listener from a Mac terminal."""

import argparse
import fcntl
import http.client
import ipaddress
import os
import plistlib
import re
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path

from scripts.lan_tls import activate_leaf, issue_leaf, openssl

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data/local/lan-https"
LABEL = "local.deck-scout.lan-https"
PORT = 8444
DOMAIN = f"gui/{os.getuid()}"
TARGET = f"{DOMAIN}/{LABEL}"
DATABASE = "postgresql+psycopg://scout@127.0.0.1:55432/scout"


def output(*command):
    return subprocess.check_output(command, text=True).strip()


def network():
    hostname = output("/usr/sbin/scutil", "--get", "LocalHostName").lower() + ".local"
    interface = output("/sbin/ifconfig", "en0")
    match = re.search(r"^\s*inet (\S+) netmask (0x[0-9a-f]+)\b", interface, re.MULTILINE)
    if not match:
        raise RuntimeError("The Mac has no IPv4 address on en0. Connect it to Wi-Fi.")
    address, mask = match.groups()
    subnet = ipaddress.IPv4Interface(f"{address}/{ipaddress.IPv4Address(int(mask, 16))}").network
    return hostname, address, str(subnet)


def launchctl(*arguments, quiet=False):
    return subprocess.run(
        ["/bin/launchctl", *arguments], capture_output=quiet, check=False
    ).returncode


def loaded():
    return launchctl("print", TARGET, quiet=True) == 0


def stop():
    if not loaded():
        return
    if launchctl("bootout", TARGET):
        raise RuntimeError("Could not stop the Deck Scout launchd job.")
    deadline = time.monotonic() + 10
    while loaded():
        if time.monotonic() >= deadline:
            raise RuntimeError("Deck Scout's launchd job has not stopped.")
        time.sleep(0.1)


def certificate_path(name):
    return DIRECTORY / "current" / name


def probe(hostname, address):
    context = ssl.create_default_context(cafile=DIRECTORY / "ca/ca.pem")
    expected = ssl.PEM_cert_to_DER_cert(certificate_path("server.pem").read_text())
    with socket.create_connection((address, PORT), timeout=2) as tcp:
        with context.wrap_socket(tcp, server_hostname=hostname) as tls:
            if tls.getpeercert(binary_form=True) != expected:
                raise RuntimeError("HTTPS is still serving a previous certificate.")
            tls.sendall(
                f"GET /api/account/session HTTP/1.1\r\nHost: {hostname}:{PORT}\r\n"
                "Connection: close\r\n\r\n".encode("ascii")
            )
            response = http.client.HTTPResponse(tls)
            response.begin()
            if response.status != 200 or response.getheader("Cache-Control") != "no-store":
                raise RuntimeError("The LAN account endpoint did not pass the HTTPS check.")


def start(hostname, address):
    if loaded():
        try:
            probe(hostname, address)
            return
        except (OSError, RuntimeError, http.client.HTTPException):
            stop()
    plist = DIRECTORY / "service.plist"
    job = {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, "-m", "scripts.lan_https", "serve"],
        "WorkingDirectory": str(ROOT),
        "RunAtLoad": True,
        "EnvironmentVariables": {"DATABASE_URL": os.environ.get("DATABASE_URL", DATABASE)},
        "StandardOutPath": str(DIRECTORY / "server.log"),
        "StandardErrorPath": str(DIRECTORY / "server.log"),
    }
    plist.write_bytes(plistlib.dumps(job))
    if launchctl("bootstrap", DOMAIN, str(plist)):
        raise RuntimeError("Could not start the Deck Scout launchd job.")
    try:
        deadline = time.monotonic() + 10
        while True:
            try:
                probe(hostname, address)
                return
            except (OSError, RuntimeError, http.client.HTTPException) as exc:
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        f"HTTPS did not start. See {DIRECTORY / 'server.log'}."
                    ) from exc
                time.sleep(0.2)
    except BaseException:
        stop()
        raise


def renew(hostname, address):
    previous = (DIRECTORY / "current").resolve(strict=True)
    leaf = issue_leaf(DIRECTORY, hostname)
    if not loaded():
        activate_leaf(DIRECTORY, leaf)
        return
    stop()
    try:
        activate_leaf(DIRECTORY, leaf)
        start(hostname, address)
    except (RuntimeError, OSError):
        activate_leaf(DIRECTORY, previous)
        start(hostname, address)
        raise


def serve():
    hostname, address, subnet = network()
    os.environ.update(
        DECK_SCOUT_LAN_HOSTNAME=hostname,
        DECK_SCOUT_LAN_IP=address,
        DECK_SCOUT_LAN_SUBNET=subnet,
        DECK_SCOUT_LAN_PORT=str(PORT),
    )
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.lan:create_lan_app",
            "--factory",
            "--host",
            address,
            "--port",
            str(PORT),
            "--workers",
            "1",
            "--no-proxy-headers",
            "--ssl-certfile",
            str(certificate_path("server.pem")),
            "--ssl-keyfile",
            str(certificate_path("server.key")),
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status", "renew", "serve"])
    action = parser.parse_args().action
    os.umask(0o077)
    if action == "serve":
        serve()
        return
    DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (DIRECTORY / "control.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == "stop":
            stop()
            print("LAN HTTPS stopped.")
            return
        hostname, address, _ = network()
        if action == "start":
            if not certificate_path("server.pem").exists():
                activate_leaf(DIRECTORY, issue_leaf(DIRECTORY, hostname))
            start(hostname, address)
        elif action == "renew":
            if not certificate_path("server.pem").exists():
                raise RuntimeError("Run start once before renewing.")
            renew(hostname, address)
        if loaded():
            probe(hostname, address)
            print(f"Running at https://{hostname}:{PORT}/")
        else:
            print("LAN HTTPS stopped.")
        if certificate_path("server.pem").exists():
            print(openssl("x509", "-in", certificate_path("server.pem"), "-noout", "-enddate"))
            print(f"Public CA: {DIRECTORY / 'ca/Deck-Scout-Home-CA.cer'}")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        RuntimeError,
        http.client.HTTPException,
        subprocess.SubprocessError,
    ) as error:
        raise SystemExit(str(error)) from error
