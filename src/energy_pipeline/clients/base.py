"""Pieces shared by the HTTP clients: responses, errors and the retry policy.

Policy: timeouts, connection errors, HTTP 429 and 5xx are retried with exponential
backoff; anything else means the request itself is wrong and is not retried.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field

import httpx
from tenacity import (
    Retrying,
    before_sleep_log,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)
from tenacity.wait import wait_base

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Base class for errors raised by the API clients."""


class NoDataError(ApiError):
    """The API has no data for that day (not published yet, or in the future)."""


class RequestError(ApiError):
    """The request is invalid, or the response is not what the data contract says."""


class UnavailableError(ApiError):
    """Temporary failure: worth retrying."""


@dataclass(frozen=True)
class ApiResponse:
    url: str
    content: bytes  # untouched response body
    # Extra columns stored next to the payload in the raw table (e.g. ``_locations``).
    metadata: Mapping[str, object] = field(default_factory=dict)


def build_retrying(max_attempts: int, wait: wait_base | None) -> Retrying:
    return Retrying(
        retry=retry_if_exception_type(UnavailableError),
        stop=stop_after_attempt(max_attempts),
        wait=wait or wait_exponential_jitter(initial=1, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )


def get_or_raise_unavailable(
    http: httpx.Client, url: str, params: Mapping[str, str]
) -> httpx.Response:
    """GET that turns timeouts and connection errors into ``UnavailableError``."""
    try:
        return http.get(url, params=params)
    except httpx.TransportError as error:
        raise UnavailableError(f"{type(error).__name__}: {error}") from error


def failure_for(response: httpx.Response, description: str) -> ApiError:
    """The error that describes an unsuccessful response."""
    message = f"HTTP {response.status_code} for {response.url}: {description}"
    if response.status_code == 429 or response.is_server_error:
        return UnavailableError(message)
    return RequestError(message)
