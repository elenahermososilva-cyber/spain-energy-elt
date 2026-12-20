"""Client for the REE REData API (see ``docs/data-contract.md``).

REE reports "no data" as HTTP 502 with a specific description: that case is not retried,
unlike real server errors.
"""

from datetime import date

import httpx
from tenacity.wait import wait_base

from energy_pipeline.clients.base import (
    ApiResponse,
    NoDataError,
    RequestError,
    build_retrying,
    failure_for,
    get_or_raise_unavailable,
)
from energy_pipeline.datasets import ReeDataset

BASE_URL = "https://apidatos.ree.es/en/datos"
NO_DATA_DESCRIPTION = "There are no data for the selected filters."


class ReeClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        max_attempts: int = 5,
        wait: wait_base | None = None,
    ) -> None:
        self._http = http or httpx.Client(timeout=60, headers={"User-Agent": "spain-energy-elt"})
        self._retrying = build_retrying(max_attempts, wait)

    def __enter__(self) -> "ReeClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._http.close()

    def fetch_day(self, dataset: ReeDataset, day: date) -> ApiResponse:
        """Fetch one local (Europe/Madrid) day of a dataset."""
        params = {
            "start_date": f"{day.isoformat()}T00:00",
            "end_date": f"{day.isoformat()}T23:59",
            "time_trunc": dataset.time_trunc,
            **dataset.geo_params,
        }
        return self._retrying(self._get, f"{BASE_URL}/{dataset.widget}", params)

    def _get(self, url: str, params: dict[str, str]) -> ApiResponse:
        response = get_or_raise_unavailable(self._http, url, params)
        if response.is_success:
            _check_has_series(response)
            return ApiResponse(url=str(response.url), content=response.content)

        description = _error_description(response)
        if description == NO_DATA_DESCRIPTION:
            raise NoDataError(f"HTTP {response.status_code} for {response.url}: {description}")
        raise failure_for(response, description)


def _error_description(response: httpx.Response) -> str:
    try:
        return str(response.json()["errors"][0]["description"])
    except (ValueError, KeyError, IndexError, TypeError):
        return response.text[:200]


def _check_has_series(response: httpx.Response) -> None:
    """Refuse to store a successful response that carries no series."""
    try:
        series = response.json()["included"]
    except (ValueError, KeyError, TypeError) as error:
        raise RequestError(f"Unexpected response body from {response.url}") from error
    if not series:
        raise RequestError(f"Response without series from {response.url}")
