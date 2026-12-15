"""Resolve the API's legacy event paths against the original WBO site."""

import re
from urllib.parse import urlsplit

from app.imports.snapshot import source_url


def event_source_url(value: str | None, wbo_event_id: int) -> str:
    if not value:
        return "https://leagues.worldbeyblade.org"
    if not isinstance(value, str):
        raise ValueError("The WBO event URL must be a string.")
    legacy = re.fullmatch(r"/?Thread-[A-Za-z0-9_-]+--([0-9]+)", value)
    if legacy:
        value = "https://worldbeyblade.org/" + value.lstrip("/")
    source_url(value)
    thread = re.fullmatch(r"/Thread-[A-Za-z0-9_-]+--([0-9]+)", urlsplit(value).path)
    if thread and int(thread[1]) != wbo_event_id:
        raise ValueError("Legacy URL event ID does not match WBOEventID.")
    return value
