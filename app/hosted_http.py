"""HTTP boundary for the hosted service, before FastAPI parses any input."""

import asyncio
import logging
import os

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

BODY_TIMEOUT = 10
operations = logging.getLogger("deck_scout.operations")
SESSION_LIMIT = 16_384
# A 4 MiB inventory can omit part_id on all 10,000 rows. The backup adds
# 18 bytes per unresolved row and a format header. Allow that expansion
# on both preview and replacement so the reviewed rows can be saved.
INVENTORY_LIMIT = 4 * 1024**2 + 192 * 1024
BODY_LIMITS = {
    "/api/account/session": SESSION_LIMIT,
    "/api/account/inventory": INVENTORY_LIMIT,
    "/api/account/inventory/preview": INVENTORY_LIMIT,
    "/api/guest/csv-preview": 640 * 1024,
}


def valid_origin(headers: Headers, origin: str):
    return headers.getlist("origin") == [origin]


def is_json(headers: Headers):
    return (
        len(headers.getlist("content-type")) == 1
        and headers["content-type"].split(";")[0].strip().lower() == "application/json"
    )


def response_headers(project: str):
    return {
        "Content-Security-Policy": (
            "default-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; "
            "form-action 'self'; script-src 'self' https://www.gstatic.com "
            "https://apis.google.com; "
            "style-src 'self'; img-src 'self'; font-src 'self'; "
            f"frame-src https://{project}.firebaseapp.com; "
            "connect-src 'self' https://identitytoolkit.googleapis.com "
            "https://securetoken.googleapis.com https://www.googleapis.com"
        ),
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }


class RedactDiagnostics(logging.Filter):
    """Server exceptions can contain request data, DSNs and SQL arguments."""

    def filter(self, record):
        if record.name != operations.name:
            record.msg = "server_event"
            record.args = ()
        record.exc_info = record.exc_text = record.stack_info = None
        return True


class HostedHTTP:
    def __init__(self, app: ASGIApp, origin: str, project: str):
        self.app = app
        self.origin = origin
        self.authority = origin.removeprefix("https://")
        self.response_headers = response_headers(project)

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secure_send(message):
            if message["type"] == "http.response.start":
                operations.info("http_status=%d", message["status"])
                headers = MutableHeaders(scope=message)
                headers.update(self.response_headers)
            await send(message)

        headers = Headers(scope=scope)
        if [host.lower() for host in headers.getlist("host")] != [self.authority]:
            return await self.reject(scope, receive, secure_send, 400, "Unrecognized host.")
        health_probe = scope["path"] == "/health" and scope["method"] in ("GET", "HEAD")
        if os.getenv("DECK_SCOUT_MAINTENANCE", "0") != "0" and not health_probe:
            return await self.reject(scope, receive, secure_send, 503, "Maintenance in progress.")
        if scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            if scope["path"].startswith("/api/") and not valid_origin(headers, self.origin):
                return await self.reject(scope, receive, secure_send, 403, "Origin check failed.")
            limit = BODY_LIMITS.get(scope["path"], 64 * 1024)
            lengths = headers.getlist("content-length")
            if lengths:
                length = lengths[0]
                if (
                    len(lengths) != 1
                    or headers.getlist("transfer-encoding")
                    or not length.isascii()
                    or not length.isdecimal()
                    or len(length) > 19
                ):
                    return await self.reject(scope, receive, secure_send, 400, "Invalid length.")
                if int(length) > limit:
                    return await self.reject(scope, receive, secure_send, 413, "Request too large.")
            body = bytearray()
            try:
                async with asyncio.timeout(BODY_TIMEOUT):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        chunk = message.get("body", b"")
                        if len(body) + len(chunk) > limit:
                            return await self.reject(
                                scope, receive, secure_send, 413, "Request too large."
                            )
                        body.extend(chunk)
                        if not message.get("more_body"):
                            break
            except TimeoutError:
                return await self.reject(scope, receive, secure_send, 408, "Upload timed out.")
            if lengths and len(body) != int(lengths[0]):
                return await self.reject(scope, receive, secure_send, 400, "Invalid length.")
            if body and not is_json(headers):
                return await self.reject(scope, receive, secure_send, 415, "Expected JSON.")

            async def replay():
                nonlocal body
                if body is None:
                    return await receive()
                data = bytes(body)
                body = None
                return {"type": "http.request", "body": data}

            return await self.app(scope, replay, secure_send)
        await self.app(scope, receive, secure_send)

    @staticmethod
    async def reject(scope, receive, send, status, detail):
        await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
