"""Ingest a date range: fetch each day, save it to the landing zone and load it.

This is the single entry point for the CLI and, later, for the Airflow tasks.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from energy_pipeline.clients.ree import ReeClient, ReeNoDataError
from energy_pipeline.datasets import Dataset
from energy_pipeline.landing import write_raw

logger = logging.getLogger(__name__)

# (day, response body, source URL) -> None
Loader = Callable[[date, bytes, str], None]


@dataclass
class IngestionResult:
    loaded: list[date] = field(default_factory=list)
    no_data: list[date] = field(default_factory=list)


def date_range(start: date, end: date) -> list[date]:
    """Every day from ``start`` to ``end``, both included."""
    if end < start:
        raise ValueError(f"end ({end}) is before start ({start})")
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def ingest(
    dataset: Dataset,
    start: date,
    end: date,
    *,
    client: ReeClient,
    landing_root: Path,
    load: Loader,
    pause_seconds: float = 0.5,
) -> IngestionResult:
    """Ingest ``dataset`` day by day.

    Days without data are reported and skipped, keeping whatever was stored before.
    Any other error stops the run; it is safe to run the same range again.
    """
    result = IngestionResult()
    for index, day in enumerate(date_range(start, end)):
        if index:
            time.sleep(pause_seconds)
        try:
            response = client.fetch_day(dataset, day)
        except ReeNoDataError:
            logger.warning("%s/%s %s: no data published", dataset.source, dataset.name, day)
            result.no_data.append(day)
            continue

        write_raw(landing_root, dataset, day, response.content)
        load(day, response.content, response.url)
        result.loaded.append(day)
        logger.info("%s/%s %s: loaded", dataset.source, dataset.name, day)
    return result
