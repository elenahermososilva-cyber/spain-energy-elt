"""REE client: URL building and error handling, with HTTP mocked by respx."""

from datetime import date

import httpx
import pytest
import respx
from tenacity import wait_none

from energy_pipeline.clients.ree import (
    ReeClient,
    ReeNoDataError,
    ReeRequestError,
    ReeUnavailableError,
)
from energy_pipeline.datasets import REE_DATASETS

DEMAND = REE_DATASETS["demand"]
DAY = date(2024, 1, 15)


@pytest.fixture
def client() -> ReeClient:
    return ReeClient(max_attempts=3, wait=wait_none())  # retries without waiting


@pytest.fixture
def api():
    with respx.mock(assert_all_called=True) as router:
        yield router


def test_requests_one_local_day_of_the_peninsular_system(client, api, api_response) -> None:
    body = api_response("ree_demand_2024-01-15.json")
    route = api.get(path="/en/datos/demanda/evolucion").respond(200, content=body)

    response = client.fetch_day(DEMAND, DAY)

    assert response.content == body
    assert dict(route.calls.last.request.url.params) == {
        "start_date": "2024-01-15T00:00",
        "end_date": "2024-01-15T23:59",
        "time_trunc": "hour",
        "geo_trunc": "electric_system",
        "geo_limit": "peninsular",
        "geo_ids": "8741",
    }


def test_prices_are_requested_without_geo_filter(client, api, api_response) -> None:
    route = api.get(path="/en/datos/mercados/precios-mercados-tiempo-real").respond(
        200, content=api_response("ree_prices_2024-01-15.json")
    )

    client.fetch_day(REE_DATASETS["prices"], DAY)

    assert "geo_limit" not in route.calls.last.request.url.params


def test_no_data_502_is_not_retried(client, api, api_response) -> None:
    route = api.get().respond(502, content=api_response("ree_error_no_data_502.json"))

    with pytest.raises(ReeNoDataError):
        client.fetch_day(DEMAND, DAY)

    assert route.call_count == 1


def test_bad_request_is_not_retried(client, api, api_response) -> None:
    route = api.get().respond(400, content=api_response("ree_error_out_of_range_400.json"))

    with pytest.raises(ReeRequestError, match="Max limit at hour level"):
        client.fetch_day(DEMAND, DAY)

    assert route.call_count == 1


@pytest.mark.parametrize(
    "failure",
    [httpx.Response(500), httpx.Response(429), httpx.Response(502), httpx.ConnectTimeout("slow")],
    ids=["500", "429", "gateway-502", "timeout"],
)
def test_temporary_failures_are_retried(client, api, api_response, failure) -> None:
    success = httpx.Response(200, content=api_response("ree_demand_2024-01-15.json"))
    route = api.get().mock(side_effect=[failure, success])

    client.fetch_day(DEMAND, DAY)

    assert route.call_count == 2


def test_gives_up_after_max_attempts(client, api) -> None:
    route = api.get().respond(503)

    with pytest.raises(ReeUnavailableError):
        client.fetch_day(DEMAND, DAY)

    assert route.call_count == 3


@pytest.mark.parametrize("body", [b"<html></html>", b"{}", b'{"included": []}'])
def test_successful_response_without_series_is_rejected(client, api, body) -> None:
    api.get().respond(200, content=body)

    with pytest.raises(ReeRequestError):
        client.fetch_day(DEMAND, DAY)
