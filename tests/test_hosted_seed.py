from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.db import Event, ImportRun, Observation, PartRecord, PublishedRefresh
from app.domain.assemblies import Build
from app.domain.models import Part
from app.imports.publish import PublishError
from scripts.hosted_seed import expected_seed, review_or_apply, source_support, verify_scores
from scripts.rehearse_hosted_seed import fixtures
from scripts.verify_neon_connectivity import direct_operator_url


def test_source_support_distinguishes_namespaces_and_excludes_other_stages():
    seed = expected_seed(fixtures())
    support = source_support(seed)
    build = Build((Part(1, "blade", "Fixture blade 4"), Part(2, "bit", "Fixture bit 3")))
    event_ids = {1: ("wbo", "1"), 2: ("ai-athlete-cup", "1")}
    combo = {"label": build.label, "events": [{"event_id": 1}, {"event_id": 2}], "event_support": 2}
    lineup = {"combos": [combo], "reported_combos": 1, "event_support": 2}
    verify_scores(lineup, [build], support, event_ids)
    combo["events"].pop()
    combo["event_support"] = lineup["event_support"] = 1
    with pytest.raises(RuntimeError, match="Source event support differs"):
        verify_scores(lineup, [build], support, event_ids)


def test_seed_apply_rejects_incomplete_layouts_and_removals(factory):
    wbo, _ = fixtures()
    missing_role = wbo.model_copy(deep=True)
    del missing_role.events[0].observations[0].parts["ratchet"]
    with pytest.raises(RuntimeError, match="incomplete assemblies"):
        review_or_apply(factory, missing_role, apply=True, allow_synthetic=True)
    review_or_apply(factory, wbo, apply=True, allow_synthetic=True)
    wbo.events[0].observations.pop()
    with pytest.raises(RuntimeError, match="remove existing rows"):
        review_or_apply(factory, wbo, apply=True, allow_synthetic=True)


def test_seed_keeps_private_capture_fields_out_of_storage(factory):
    wbo, _ = fixtures()
    wbo.parts[0].raw["PlayerID"] = "private"
    wbo.events[0].raw = {
        "PlayerID": "private",
        "_deck_scout_stage_verification": {"verified_on": "2026-12-01", "PlayerID": "private"},
    }
    review_or_apply(factory, wbo, apply=True, allow_synthetic=True)
    with factory() as session:
        metadata = session.scalars(select(PartRecord.metadata_json))
        assert all("PlayerID" not in raw for raw in metadata)
        assert session.scalar(select(Event.raw).where(Event.local_id == "1")) == {
            "_deck_scout_stage_verification": {"verified_on": "2026-12-01"}
        }
    assert wbo.events[0].raw["PlayerID"] == "private"


def test_seed_rejects_reserved_utc_boundary_before_writing(factory):
    wbo, ai = fixtures()
    wbo.events[0].wbo_event_id = 1
    wbo.events[1].wbo_event_id = 2
    wbo.events[0].occurred_at = datetime.fromisoformat("2026-12-18T01:00:00+00:00")
    wbo.events[0].timezone = "America/Chicago"
    with pytest.raises(PublishError, match="Reserved"):
        expected_seed([wbo, ai])
    with pytest.raises(PublishError, match="Reserved"):
        review_or_apply(factory, wbo, apply=True, allow_synthetic=True)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0
        assert session.scalar(select(func.count()).select_from(Observation)) == 0
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 0
        assert session.scalar(select(func.count()).select_from(ImportRun)) == 0


def test_seed_apply_rolls_back_atomically_on_refresh_failure(factory, monkeypatch):
    wbo, _ = fixtures()

    def boom(*args, **kwargs):
        raise RuntimeError("refresh write failed")

    monkeypatch.setattr("scripts.hosted_seed.record_published_refresh", boom)
    with pytest.raises(RuntimeError, match="refresh write failed"):
        review_or_apply(factory, wbo, apply=True, allow_synthetic=True)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0
        assert session.scalar(select(func.count()).select_from(Observation)) == 0
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 0
        assert (
            session.scalar(
                select(func.count()).select_from(ImportRun).where(ImportRun.status == "success")
            )
            == 0
        )
        assert (
            session.scalar(
                select(func.count()).select_from(ImportRun).where(ImportRun.status == "failed")
            )
            == 1
        )


def test_seed_rejects_missing_or_duplicate_wbo_ids():
    wbo, ai = fixtures()
    wbo.events[0].wbo_event_id = 1
    wbo.events[1].wbo_event_id = 1
    with pytest.raises(RuntimeError, match="Duplicate WBO event ID"):
        expected_seed([wbo, ai])


@pytest.mark.parametrize("digest", [None, "f" * 64])
def test_seed_replay_rejects_overwriting_later_correction(factory, digest):
    from app.imports.publish import apply_publish
    from scripts.rehearse_publish_wbo import make_request

    wbo, _ = fixtures()
    review_or_apply(factory, wbo, apply=True, allow_synthetic=True)

    corrected = wbo.model_copy(deep=True)
    corrected.events[0].timezone = "America/New_York"
    corr_req = make_request(corrected, coverage_note="Timezone corrected.")
    apply_publish(factory, corr_req, confirm_sha256=corr_req.approval.snapshot_sha256)

    with pytest.raises(PublishError, match="Stale replay"):
        review_or_apply(factory, wbo, apply=True, allow_synthetic=True, snapshot_sha256=digest)

    with factory() as session:
        assert session.scalar(select(Event.timezone).where(Event.local_id == "1")) == (
            "America/New_York"
        )
        latest = session.scalar(
            select(PublishedRefresh).order_by(
                PublishedRefresh.published_at.desc(), PublishedRefresh.id.desc()
            )
        )
        assert latest is not None and latest.first_event_date == "2026-12-01"


def test_seed_rejects_new_batch_after_initial_import(factory):
    wbo, _ = fixtures()
    review_or_apply(factory, wbo, apply=True, allow_synthetic=True)
    later = wbo.model_copy(deep=True)
    for event in later.events:
        event.wbo_event_id += 10
        event.local_id = str(event.wbo_event_id)
    later.parts[0].raw["Lifecycle"] = "banned"
    with pytest.raises(PublishError, match="Stale replay"):
        review_or_apply(factory, later, apply=True, allow_synthetic=True)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == len(wbo.events)
        assert session.scalar(select(func.count()).select_from(PublishedRefresh)) == 1
        assert all(
            raw["Lifecycle"] == "available"
            for raw in session.scalars(select(PartRecord.metadata_json))
        )


def test_direct_operator_requires_verified_tls_and_owner_login():
    direct = (
        "postgresql+psycopg://deck_scout_owner:fixture@ep-example.us-west-2.aws.neon.tech/deck_scout"
        "?sslmode=verify-full&sslrootcert=system&channel_binding=require"
    )
    assert direct_operator_url(direct).username == "deck_scout_owner"
    for invalid in (direct.replace("verify-full", "require"), direct.replace("_owner", "_runtime")):
        with pytest.raises(RuntimeError, match="direct operator"):
            direct_operator_url(invalid)
