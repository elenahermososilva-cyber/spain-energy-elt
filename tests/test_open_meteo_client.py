"""Open-Meteo client: request building, shape checks and error handling (HTTP mocked)."""

import json
from datetime import date

import httpx
import pytest
import respx
from tenacity import wait_none

from energy_pipeline.clients.base import RequestError, UnavailableError
from energy_pipeline.clients.open_meteo import BASE_URL, HOURLY_VARIABLES, OpenMeteoClient
from energy_pipeline.locations import LOCATIONS

DAY = date(2024, 1, 15)


@pytest.fixture
def client() -> OpenMeteoClient:
    return OpenMeteoClient(max_attempts=3, wait=wait_none())  # retries without waiting


@pytest.fixture
def api():
    with respx.mock(assert_all_called=True) as router:
        yield router.get(BASE_URL)


def test_requests_one_utc_day_for_every_location_in_gmt(client, api, api_response) -> None:
    body = api_response("open_meteo_2024-01-15.json")
    route = api.respond(200, content=body)

    response = client.fetch_day(DAY)

    params = dict(route.calls.last.request.url.params)
    assert params["latitude"].split(",") == [str(city.latitude) for city in LOCATIONS]
    assert params["longitude"].split(",") == [str(city.longitude) for city in LOCATIONS]
    assert (params["start_date"], params["end_date"]) == ("2024-01-15", "2024-01-15")
    assert params["timezone"] == "GMT"
    assert params["hourly"].split(",") == list(HOURLY_VARIABLES)
    assert response.content == body  # stored untouched


def test_the_request_order_of_the_cities_travels_with_the_response(client, api, api_response):
    api.respond(200, content=api_response("open_meteo_2024-01-15.json"))

    response = client.fetch_day(DAY)

    assert response.metadata == {"_locations": [city.key for city in LOCATIONS]}
    returned = json.loads(response.content)
    assert [round(entry["latitude"]) for entry in returned] == [
        round(city.latitude) for city in LOCATIONS
    ]  # the fixture really is in this order


def test_invalid_request_is_not_retried(client, api, api_response) -> None:
    route = api.respond(400, content=api_response("open_meteo_error_400.json"))

    with pytest.raises(RequestError, match="Invalid value"):
        client.fetch_day(DAY)

    assert route.call_count == 1


@pytest.mark.parametrize(
    "failure",
    [httpx.Response(500), httpx.Response(429), httpx.ConnectTimeout("slow")],
    ids=["500", "rate-limit-429", "timeout"],
)
def test_temporary_failures_are_retried(client, api, api_response, failure) -> None:
    success = httpx.Response(200, content=api_response("open_meteo_2024-01-15.json"))
    route = api.mock(side_effect=[failure, success])

    client.fetch_day(DAY)

    assert route.call_count == 2


def test_gives_up_after_max_attempts(client, api) -> None:
    route = api.respond(503)

    with pytest.raises(UnavailableError):
        client.fetch_day(DAY)

    assert route.call_count == 3


def test_a_body_that_breaks_the_contract_is_rejected(client, api, api_response) -> None:
    locations = json.loads(api_response("open_meteo_2024-01-15.json"))
    short_day = json.loads(api_response("open_meteo_2024-01-15.json"))
    short_day[0]["hourly"]["time"] = short_day[0]["hourly"]["time"][:23]
    missing_variable = json.loads(api_response("open_meteo_2024-01-15.json"))
    del missing_variable[0]["hourly"]["cloud_cover"]

    bodies = [b"<html></html>", json.dumps(locations[0]), json.dumps(locations[:3]),
              json.dumps(short_day), json.dumps(missing_variable)]  # fmt: skip
    for body in bodies:
        api.respond(200, content=body)
        with pytest.raises(RequestError, match="Unexpected response body"):
            client.fetch_day(DAY)
