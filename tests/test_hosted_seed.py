import pytest

from app.domain.assemblies import Build
from app.domain.models import Part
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


def test_direct_operator_requires_verified_tls_and_owner_login():
    direct = (
        "postgresql+psycopg://deck_scout_owner:fixture@ep-example.us-west-2.aws.neon.tech/deck_scout"
        "?sslmode=verify-full&sslrootcert=system&channel_binding=require"
    )
    assert direct_operator_url(direct).username == "deck_scout_owner"
    for invalid in (direct.replace("verify-full", "require"), direct.replace("_owner", "_runtime")):
        with pytest.raises(RuntimeError, match="direct operator"):
            direct_operator_url(invalid)
