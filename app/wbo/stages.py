"""Reviewed stage metadata tied to an exact source event, never inferred from Format=10."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.models import normalize
from app.imports.snapshot import source_url
from app.wbo.client import Tournament
from app.wbo.urls import event_source_url


class StageVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_title: str = Field(min_length=1, max_length=400)
    event_url: str
    source_url: str
    verified_on: date
    method: str = Field(min_length=10, max_length=300)
    first_battle_type: int | None = Field(default=None, ge=0, le=5)
    finals_battle_type: int | None = Field(default=None, ge=0, le=5)
    first_stage_label: str | None = Field(default=None, max_length=200)
    finals_stage_label: str | None = Field(default=None, max_length=200)

    _urls = field_validator("event_url", "source_url")(source_url)

    @model_validator(mode="after")
    def require_stage_evidence(self):
        if self.first_battle_type is None and self.finals_battle_type is None:
            raise ValueError("A verification must establish at least one stage.")
        for value, label in (
            (self.first_battle_type, self.first_stage_label),
            (self.finals_battle_type, self.finals_stage_label),
        ):
            if value is not None and not label:
                raise ValueError("Each verified stage needs the organizer's displayed stage label.")
            if value == 1 and "3on3" not in normalize(label or ""):
                raise ValueError("A 3on3 verification needs an explicitly matching stage label.")
        return self

    def match_event(self, event: Tournament):
        if normalize(self.event_title) != normalize(event.title):
            raise ValueError(
                f"Stage verification title does not match WBO event {event.wbo_event_id}."
            )
        link = event.model_extra.get("MyBBLink")
        actual = event_source_url(link, event.wbo_event_id) if link else ""
        if actual.rstrip("/") != self.event_url.rstrip("/"):
            raise ValueError(
                f"Stage verification URL does not match WBO event {event.wbo_event_id}."
            )


def parse_verifications(data: dict | None) -> dict[int, StageVerification]:
    result = {}
    for key, value in (data or {}).items():
        if not isinstance(key, str) or not key.isdecimal() or int(key) < 1:
            raise ValueError("Stage verification keys must be positive WBOEventID strings.")
        if int(key) in result:
            raise ValueError("Duplicate numeric WBOEventID in stage verifications.")
        result[int(key)] = StageVerification.model_validate(value)
    return result
