import pytest

from app.domain.placement import podium_support


def test_podium_weights_cap_event_and_exclude_stage_and_format():
    def row(event, placing, **changes):
        return {
            "key": (1, 2, 3),
            "event_id": event,
            "placement": placing,
            "finals": True,
            "verified_finals": True,
            **changes,
        }

    rows = [
        row(1, 3),
        row(1, 1),
        row(1, 2),
        row(2, 2),
        row(3, 1, finals=False),
        row(4, 1, verified_finals=False),
    ]
    assert podium_support(rows) == {(1, 2, 3): 5}
    assert podium_support(rows + rows) == podium_support(rows)
    assert podium_support(list(reversed(rows))) == podium_support(rows)


@pytest.mark.parametrize("placing", [None, 0, 4, True, "1"])
def test_invalid_podium_placing_is_not_silently_imputed(placing):
    with pytest.raises(ValueError):
        podium_support(
            [
                {
                    "key": (1, 2, 3),
                    "event_id": 1,
                    "placement": placing,
                    "finals": True,
                    "verified_finals": True,
                }
            ]
        )
