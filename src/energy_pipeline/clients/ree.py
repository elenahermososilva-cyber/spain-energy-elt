"""Client for the REE REData API.

Error handling follows ``docs/data-contract.md``:

* timeouts, connection errors, HTTP 429 and 5xx are retried with exponential backoff;
* the "no data" answer (HTTP 502 with a specific description) is **not** retried;
* any other 4xx means the request is wrong, so it is not retried either.
"""

import logging
from dataclasses import dataclass
from datetime import date

import httpx
from tenacity import (
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from tenacity.wait import wait_base

from energy_pipeline.datasets import Dataset

logger = logging.getLogger(__name__)

BASE_URL = "https://apidatos.ree.es/en/datos"
NO_DATA_DESCRIPTION = "There are no data for the selected filters."


class ReeError(Exception):
    """Base class for REE API errors."""


class ReeNoDataError(ReeError):
    """The API has no data for that day (not published yet, or in the future)."""


class ReeRequestError(ReeError):
    """The request is invalid, or the response is not what the contract says."""


class ReeUnavailableError(ReeError):
    """Temporary failure: worth retrying."""


@dataclass(frozen=True)
class ApiResponse:
    url: str
    content: bytes  # untouched response body


class ReeClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        max_attempts: int = 5,
        wait: wait_base | None = None,
    ) -> None:
        self._http = http or httpx.Client(timeout=60, headers={"User-Agent": "spain-energy-elt"})
        self._retrying = Retrying(
            retry=retry_if_exception_type(ReeUnavailableError),
            stop=stop_after_attempt(max_attempts),
            wait=wait or wait_exponential_jitter(initial=1, max=30),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )

    def __enter__(self) -> "ReeClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._http.close()

    def fetch_day(self, dataset: Dataset, day: date) -> ApiResponse:
        """Fetch one local (Europe/Madrid) day of a dataset."""
        params = {
            "start_date": f"{day.isoformat()}T00:00",
            "end_date": f"{day.isoformat()}T23:59",
            "time_trunc": dataset.time_trunc,
            **dataset.geo_params,
        }
        return self._retrying(self._get, f"{BASE_URL}/{dataset.widget}", params)

    def _get(self, url: str, params: dict[str, str]) -> ApiResponse:
        try:
            response = self._http.get(url, params=params)
        except httpx.TransportError as error:  # timeouts and connection errors
            raise ReeUnavailableError(f"{type(error).__name__}: {error}") from error

        if response.is_success:
            _check_has_series(response)
            return ApiResponse(url=str(response.url), content=response.content)

        description = _error_description(response)
        message = f"HTTP {response.status_code} for {response.url}: {description}"
        if description == NO_DATA_DESCRIPTION:
            raise ReeNoDataError(message)
        if response.status_code == 429 or response.is_server_error:
            raise ReeUnavailableError(message)
        raise ReeRequestError(message)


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
        raise ReeRequestError(f"Unexpected response body from {response.url}") from error
    if not series:
        raise ReeRequestError(f"Response without series from {response.url}")
