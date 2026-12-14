import httpx
import pytest

from app.wbo.client import WboClient, WboError, WboNotFound


def test_catalog_retains_unknown_fields_and_typed_id_collisions():
    payload = {
        "Blades": [{"ID": 1, "Name": "Test blade", "RatchetIntegrated": True}],
        "Ratchets": [{"ID": 1, "Name": "Test ratchet", "Simple": True}],
        "Bits": [{"ID": 1, "Name": "Test bit", "Combined": False}],
        "FutureCatalogArray": [],
    }
    with WboClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as api:
        data = api.catalog()
    assert data.blades[0].model_extra["RatchetIntegrated"] is True
    assert data.blades[0].id == data.bits[0].id == 1
    assert "FutureCatalogArray" in data.model_extra


def test_tournament_pagination_and_empty_page():
    def handler(request):
        assert request.url.params["page"] == "2"
        assert request.url.params["per_page"] == "5"
        return httpx.Response(
            200,
            json={
                "Tournaments": [],
                "Page": 2,
                "TotalPages": 2,
                "TotalItems": 5,
                "ItemsPerPage": 5,
            },
        )

    with WboClient(transport=httpx.MockTransport(handler)) as api:
        assert api.tournaments(page=2).tournaments == []


def test_wbo_event_id_is_used_and_nullable_components_retained():
    def handler(request):
        assert request.url.path.endswith("/1234")
        return httpx.Response(
            200,
            json={
                "EventID": 1234,
                "TournamentTitle": "Synthetic test",
                "Combos": [
                    {
                        "ID": 7,
                        "First": True,
                        "Finals": True,
                        "Blade": None,
                        "Ratchet": None,
                        "Bit": {"ID": 1, "Name": "Test bit"},
                        "LockChip": {"ID": 5, "Name": "Test chip"},
                    }
                ],
            },
        )

    with WboClient(transport=httpx.MockTransport(handler)) as api:
        row = api.winning_combos(wbo_event_id=1234).combos[0]
    assert row.blade is None and row.ratchet is None
    assert row.first and row.finals
    assert row.model_extra["LockChip"]["ID"] == 5


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_permanent_errors_are_not_retried_or_marked_absent(status):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status)

    error = WboNotFound if status == 404 else WboError
    with WboClient(transport=httpx.MockTransport(handler)) as api:
        with pytest.raises(error):
            api.catalog()
    assert len(calls) == 1


def test_502_and_rate_limit_retry_bounded_with_retry_after():
    responses = iter(
        [
            httpx.Response(502),
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(200, json={"Blades": [], "Ratchets": [], "Bits": []}),
        ]
    )
    waits = []
    with WboClient(
        transport=httpx.MockTransport(lambda _: next(responses)), sleep=waits.append
    ) as api:
        assert api.catalog().blades == []
    assert waits == [1.0, 2.0]


def test_long_retry_after_stops_instead_of_retrying_too_early():
    waits = []
    with WboClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(429, headers={"Retry-After": "60"})),
        sleep=waits.append,
    ) as api:
        with pytest.raises(WboError, match="longer wait"):
            api.catalog()
    assert not waits


def test_network_failure_and_invalid_json_are_explicit():
    def handler(request):
        raise httpx.ConnectError("Synthetic connection failure", request=request)

    waits = []
    with WboClient(transport=httpx.MockTransport(handler), sleep=waits.append) as api:
        with pytest.raises(WboError, match="network"):
            api.catalog()
    assert waits == [1.0, 2.0]
    with WboClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, text="not json"))
    ) as api:
        with pytest.raises(WboError, match="invalid JSON"):
            api.catalog()


def test_mismatched_response_event_id_is_rejected():
    with WboClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={
                    "EventID": 99,
                    "TournamentTitle": "Synthetic",
                    "Combos": [],
                },
            )
        )
    ) as api:
        with pytest.raises(WboError, match="EventID"):
            api.winning_combos(wbo_event_id=100)


def test_documented_title_and_format_filters_are_encoded():
    def handler(request):
        assert request.url.params["search"] == "Event #15"
        assert request.url.params["format"] == "10"
        return httpx.Response(
            200,
            json={
                "Tournaments": [],
                "Page": 1,
                "TotalPages": 1,
                "TotalItems": 0,
                "ItemsPerPage": 5,
            },
        )

    with WboClient(transport=httpx.MockTransport(handler)) as api:
        assert api.tournaments(search=" Event #15 ", format_code=10).tournaments == []


@pytest.mark.parametrize(
    "parameters", [{"search": " "}, {"search": "x" * 101}, {"format_code": 11}]
)
def test_invalid_tournament_filters_make_no_request(parameters):
    def unexpected_request(_):
        raise AssertionError("Invalid filters must not make a request.")

    with WboClient(transport=httpx.MockTransport(unexpected_request)) as api:
        with pytest.raises(ValueError):
            api.tournaments(**parameters)
