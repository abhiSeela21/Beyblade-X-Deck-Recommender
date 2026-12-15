import pytest

from app.wbo.urls import event_source_url


@pytest.mark.parametrize("link", ["Thread-Synthetic-Event--700", "/Thread-Synthetic-Event--700"])
def test_legacy_paths_resolve_to_original_wbo_host(link):
    assert event_source_url(link, 700) == "https://worldbeyblade.org/Thread-Synthetic-Event--700"


@pytest.mark.parametrize(
    "link",
    [
        "Thread-Synthetic-Event--701",
        "https://worldbeyblade.org/Thread-Synthetic-Event--701",
        "//example.com/Thread-Synthetic-Event--700",
        "https://example.com/Thread-Synthetic-Event--700",
        "../Thread-Synthetic-Event--700",
        "Thread-Synthetic-Event--700?next=https://example.com",
        "Thread-Synthetic-Event--700#fragment",
        "Thread-Synthetic/../Event--700",
        "Thread-Synthetic%2fEvent--700",
        "https://worldbeyblade.org@evil.example/Thread-Synthetic-Event--700",
    ],
)
def test_mismatched_or_unrecognized_legacy_links_are_rejected(link):
    with pytest.raises(ValueError):
        event_source_url(link, 700)


def test_absolute_links_and_missing_link_fallback_are_preserved():
    link = "https://worldbeyblade.org/tournaments/synthetic-event/"
    assert event_source_url(link, 700) == link
    assert event_source_url(None, 700) == "https://leagues.worldbeyblade.org"
