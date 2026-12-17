import json
from pathlib import Path

import pytest

from app.wbo.client import Tournament
from app.wbo.stages import StageVerification, parse_verifications


@pytest.fixture
def stage():
    return {
        "event_title": "Synthetic event",
        "event_url": "https://worldbeyblade.org/Thread-test",
        "source_url": "https://worldbeyblade.org/Thread-test",
        "verified_on": "2026-12-13",
        "method": "Synthetic source verification for isolated tests.",
        "first_battle_type": 1,
        "first_stage_label": "3on3 · 4-point · Swiss",
    }


def test_reviewed_registry_has_explicit_evidence_for_each_stage():
    path = Path(__file__).resolve().parents[1] / "data" / "verified_stages.json"
    verifications = parse_verifications(json.loads(path.read_text()))
    assert len(verifications) >= 5
    for verification in verifications.values():
        for battle_type, label in (
            (verification.first_battle_type, verification.first_stage_label),
            (verification.finals_battle_type, verification.finals_stage_label),
        ):
            # A reviewed event may establish only one eligible stage.
            # Unknown Counter finals must not be invented as verified 3on3.
            assert bool(label) == (battle_type is not None)


@pytest.mark.parametrize("field", ["first_stage_label", "source_url", "event_url", "method"])
def test_missing_provenance_is_rejected(stage, field):
    del stage[field]
    with pytest.raises(ValueError):
        StageVerification.model_validate(stage)


def test_title_and_url_must_match_captured_event(stage):
    verified = StageVerification.model_validate(stage)
    event = Tournament.model_validate(
        {
            "ID": 7,
            "WBOEventID": 700,
            "Title": "Synthetic event",
            "Format": 10,
            "EventTime": "2026-12-01T12:00:00Z",
            "MyBBLink": stage["event_url"],
        }
    )
    verified.match_event(event)
    with pytest.raises(ValueError, match="title"):
        verified.match_event(event.model_copy(update={"title": "Another event"}))
    changed = event.model_copy(update={"MyBBLink": "https://worldbeyblade.org/Thread-other"})
    with pytest.raises(ValueError, match="URL"):
        verified.match_event(changed)


def test_unknown_and_non_3on3_stages_are_not_promoted(stage):
    stage["finals_battle_type"] = 0
    stage["finals_stage_label"] = "1on1 · Single Elim."
    verified = StageVerification.model_validate(stage)
    assert verified.finals_battle_type == 0
    assert (
        StageVerification.model_validate(
            {
                **stage,
                "finals_battle_type": None,
                "finals_stage_label": None,
            }
        ).finals_battle_type
        is None
    )
    with pytest.raises(ValueError, match="explicitly matching"):
        StageVerification.model_validate({**stage, "first_stage_label": "1on1"})


def test_stage_keys_are_real_positive_identifiers(stage):
    with pytest.raises(ValueError, match="positive"):
        parse_verifications({"not-an-id": stage})
