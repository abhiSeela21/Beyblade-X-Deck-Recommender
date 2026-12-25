"""Small, read-only WBO client. Its contract still requires a real-payload check.

Nothing imports this client during app startup. A 404 is deliberately not treated
as proof of an absent report. Extra source fields are retained for later mapping.
"""

import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx
from pydantic import BaseModel, ConfigDict, Field

BASE_URL = "https://leagues.worldbeyblade.org"


class SourceModel(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True, populate_by_name=True)


class CatalogPart(SourceModel):
    id: int = Field(alias="ID", ge=1)
    name: str = Field(alias="Name", min_length=1)


class Catalog(SourceModel):
    blades: list[CatalogPart] = Field(alias="Blades")
    ratchets: list[CatalogPart] = Field(alias="Ratchets")
    bits: list[CatalogPart] = Field(alias="Bits")


class Tournament(SourceModel):
    local_id: int = Field(alias="ID", ge=1)
    wbo_event_id: int = Field(alias="WBOEventID", ge=1)
    title: str = Field(alias="Title", min_length=1)
    format_code: int = Field(alias="Format")
    event_time: str = Field(alias="EventTime", min_length=1)


class TournamentPage(SourceModel):
    tournaments: list[Tournament] = Field(alias="Tournaments")
    page: int = Field(alias="Page", ge=1)
    total_pages: int = Field(alias="TotalPages", ge=1)
    total_items: int = Field(alias="TotalItems", ge=0)
    items_per_page: int = Field(alias="ItemsPerPage", ge=1)


class WinningCombo(SourceModel):
    id: int = Field(alias="ID", ge=1)
    first: bool = Field(alias="First")
    finals: bool = Field(alias="Finals")
    blade: CatalogPart | None = Field(default=None, alias="Blade")
    ratchet: CatalogPart | None = Field(default=None, alias="Ratchet")
    bit: CatalogPart | None = Field(default=None, alias="Bit")


class WinningCombos(SourceModel):
    event_id: int = Field(alias="EventID", ge=1)
    tournament_title: str = Field(alias="TournamentTitle")
    combos: list[WinningCombo] = Field(alias="Combos")


class WboError(RuntimeError):
    pass


class WboNotFound(WboError):
    """The upstream meaning of 404 is unverified; keep existing evidence."""


class WboClient:
    def __init__(self, *, transport=None, sleep=time.sleep, max_attempts=3, capture=None):
        if not 1 <= max_attempts <= 3:
            raise ValueError("Use between one and three attempts.")
        self.sleep = sleep
        self.capture = capture
        self.max_attempts = max_attempts
        self.http = httpx.Client(
            base_url=BASE_URL,
            timeout=httpx.Timeout(10.0, connect=3.0),
            follow_redirects=False,
            headers={"User-Agent": "BeybladeXDeckScout/0.1 (local contract verification)"},
            transport=transport,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.http.close()

    @staticmethod
    def retry_delay(response: httpx.Response, attempt: int) -> float:
        value = response.headers.get("Retry-After")
        if value:
            try:
                delay = float(value)
            except ValueError:
                try:
                    timestamp = parsedate_to_datetime(value)
                    delay = (timestamp - datetime.now(UTC)).total_seconds()
                except (ValueError, TypeError):
                    delay = 2**attempt
            # A long server-requested wait should stop the small manual job, not retry early.
            if delay > 10:
                raise WboError("Upstream requested a longer wait; retry this manual job later.")
            return max(0.0, delay)
        return float(min(2**attempt, 4))

    def _get(self, path: str, **params):
        for attempt in range(self.max_attempts):
            try:
                response = self.http.get(path, params=params)
            except httpx.TransportError as exc:
                if attempt + 1 == self.max_attempts:
                    raise WboError(
                        "WBO network request failed; existing evidence is unchanged."
                    ) from exc
                self.sleep(float(2**attempt))
                continue
            if response.status_code in {429, 502}:
                if attempt + 1 == self.max_attempts:
                    raise WboError(f"WBO returned HTTP {response.status_code}; retry later.")
                self.sleep(self.retry_delay(response, attempt))
                continue
            if response.status_code == 404:
                raise WboNotFound("WBO returned 404; report absence has not been established.")
            if response.status_code != 200:
                # Avoid logging response bodies, credentials, or arbitrary upstream error text.
                raise WboError(
                    f"WBO returned HTTP {response.status_code}; verify the request contract."
                )
            try:
                data = response.json()
            except ValueError as exc:
                raise WboError("WBO returned invalid JSON.") from exc
            if self.capture is not None:
                self.capture(data)
            return data
        raise AssertionError("Attempt loop must return or raise.")

    def catalog(self) -> Catalog:
        return Catalog.model_validate(self._get("/api/parts/x"))

    def tournaments(
        self,
        *,
        page: int = 1,
        per_page: int = 5,
        search: str | None = None,
        format_code: int | None = None,
    ) -> TournamentPage:
        # This is our local request-size budget, not a claim about the API's maximum.
        if page < 1 or not 1 <= per_page <= 50:
            raise ValueError("Use page >= 1 and a local page size between 1 and 50.")
        parameters = {"page": page, "per_page": per_page}
        if search is not None:
            if not search.strip() or len(search) > 100:
                raise ValueError("Tournament title search needs 1–100 characters.")
            parameters["search"] = search.strip()
        if format_code is not None:
            if not 0 <= format_code <= 10:
                raise ValueError("Tournament format code must be between 0 and 10.")
            parameters["format"] = format_code
        return TournamentPage.model_validate(self._get("/api/tournament/list", **parameters))

    def winning_combos(self, *, wbo_event_id: int) -> WinningCombos:
        if wbo_event_id < 1:
            raise ValueError("A positive WBOEventID is required, not the local tournament ID.")
        result = WinningCombos.model_validate(
            self._get(f"/api/tournament/winning-combos/{wbo_event_id}")
        )
        if result.event_id != wbo_event_id:
            raise WboError("Response EventID does not match the requested WBOEventID.")
        return result
