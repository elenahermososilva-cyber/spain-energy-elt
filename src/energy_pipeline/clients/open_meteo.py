"""Client for the Open-Meteo historical weather API (see ``docs/data-contract.md``).

One request returns one UTC day for every location. Always asked in GMT: with a local time
zone the API hides the repeated hour of the October clock change.
"""

from collections.abc import Sequence
from datetime import date

import httpx
from tenacity.wait import wait_base

from energy_pipeline.clients.base import (
    ApiResponse,
    RequestError,
    build_retrying,
    failure_for,
    get_or_raise_unavailable,
)
from energy_pipeline.locations import LOCATIONS, Location

BASE_URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "cloud_cover",
    "wind_speed_100m",
    "shortwave_radiation",
    "precipitation",
)
HOURS_PER_UTC_DAY = 24


class OpenMeteoClient:
    def __init__(
        self,
        locations: Sequence[Location] = LOCATIONS,
        http: httpx.Client | None = None,
        max_attempts: int = 5,
        wait: wait_base | None = None,
    ) -> None:
        self._locations = tuple(locations)
        self._http = http or httpx.Client(timeout=60, headers={"User-Agent": "spain-energy-elt"})
        self._retrying = build_retrying(max_attempts, wait)

    def __enter__(self) -> "OpenMeteoClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._http.close()

    def fetch_day(self, day: date) -> ApiResponse:
        """Fetch one UTC day of hourly weather for every location."""
        params = {
            "latitude": ",".join(str(location.latitude) for location in self._locations),
            "longitude": ",".join(str(location.longitude) for location in self._locations),
            "start_date": day.isoformat(),
            "end_date": day.isoformat(),
            "hourly": ",".join(HOURLY_VARIABLES),
            "timezone": "GMT",
        }
        return self._retrying(self._get, params)

    def _get(self, params: dict[str, str]) -> ApiResponse:
        response = get_or_raise_unavailable(self._http, BASE_URL, params)
        if not response.is_success:
            raise failure_for(response, _error_reason(response))

        self._check_shape(response)
        return ApiResponse(
            url=str(response.url),
            content=response.content,
            metadata={"_locations": [location.key for location in self._locations]},
        )

    def _check_shape(self, response: httpx.Response) -> None:
        """Refuse to store a body that does not match the data contract."""
        try:
            body = response.json()
            valid = (
                isinstance(body, list)
                and len(body) == len(self._locations)
                and all(_has_full_day(entry) for entry in body)
            )
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise RequestError(f"Unexpected response body from {response.url}")


def _has_full_day(entry: dict) -> bool:
    hourly = entry["hourly"]
    return len(hourly["time"]) == HOURS_PER_UTC_DAY and all(
        variable in hourly for variable in HOURLY_VARIABLES
    )


def _error_reason(response: httpx.Response) -> str:
    try:
        return str(response.json()["reason"])
    except (ValueError, KeyError, TypeError):
        return response.text[:200]
