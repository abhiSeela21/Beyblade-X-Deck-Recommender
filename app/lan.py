"""Run a restricted HTTPS entry point for devices on the home network."""

import ipaddress
import os
import re

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.main import create_app

READ_PATHS = {
    "/",
    "/parts",
    "/evidence",
    "/events",
    "/tournaments",
    "/api/meta/blades",
    "/api/meta/combos",
    "/api/meta/parts",
    "/static/app.js",
    "/static/theme.js",
    "/static/style.css",
    "/static/mark.svg",
    "/api/account/session",
    "/api/account/inventory",
}
READ_DETAIL = re.compile(r"/(?:api/meta/blades|tournaments)/[0-9]+")
WRITE_PATHS = {
    ("POST", "/api/account/login"),
    ("POST", "/api/account/logout"),
    ("POST", "/api/account/recommendations"),
    ("POST", "/api/account/inventory/csv-preview"),
    ("PUT", "/api/account/inventory"),
}
QUANTITY_PATH = re.compile(r"/api/account/inventory/[0-9]+")
LOCAL_HOSTNAME = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.local", re.IGNORECASE | re.ASCII
)
PRIVATE_NETWORKS = tuple(
    ipaddress.IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


class LanApplication:
    def __init__(self, app, host, subnet, port=8443, hostname=None):
        network = ipaddress.IPv4Network(subnet)
        address = ipaddress.IPv4Address(host)
        if address not in network or not any(
            network.subnet_of(private) for private in PRIVATE_NETWORKS
        ):
            raise ValueError("Use a private IPv4 address within the configured LAN subnet.")
        if hostname is not None and not LOCAL_HOSTNAME.fullmatch(hostname):
            raise ValueError("Use the Mac's Bonjour .local hostname.")
        self.app = app
        self.network = network
        self.authority = f"{hostname or address}:{port}".lower()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        headers = Headers(scope=scope)
        client = scope.get("client")
        if (
            scope["scheme"] != "https"
            or [host.lower() for host in headers.getlist("host")] != [self.authority]
            or not client
            or ipaddress.ip_address(client[0]) not in self.network
        ):
            response = JSONResponse(
                {"detail": "Use the local HTTPS address from your home network."}, status_code=403
            )
            await response(scope, receive, send)
            return
        method, path = scope["method"], scope["path"]
        allowed = (
            (method in {"GET", "HEAD"} and (path in READ_PATHS or READ_DETAIL.fullmatch(path)))
            or (method, path) in WRITE_PATHS
            or (method == "PATCH" and QUANTITY_PATH.fullmatch(path))
        )
        if not allowed:
            await JSONResponse({"detail": "Not found."}, status_code=404)(scope, receive, send)
            return
        scope.setdefault("state", {})["lan_sync"] = True
        await self.app(scope, receive, send)


def create_lan_app():
    return LanApplication(
        create_app(),
        os.environ["DECK_SCOUT_LAN_IP"],
        os.environ["DECK_SCOUT_LAN_SUBNET"],
        port=int(os.environ.get("DECK_SCOUT_LAN_PORT", "8443")),
        hostname=os.environ.get("DECK_SCOUT_LAN_HOSTNAME"),
    )
