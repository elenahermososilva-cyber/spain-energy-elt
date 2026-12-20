"""Ready-to-run jobs: build the client and the connection from the settings.

The CLI and the Airflow DAGs call these, so they behave the same way.
"""

from datetime import date
from functools import partial

from energy_pipeline.clients.open_meteo import OpenMeteoClient
from energy_pipeline.clients.ree import ReeClient
from energy_pipeline.config import IngestionSettings, WarehouseSettings
from energy_pipeline.datasets import OPEN_METEO_WEATHER, REE_DATASETS
from energy_pipeline.loaders import connect, init_schema, load_raw
from energy_pipeline.pipeline import IngestionResult, ingest


def run_ree_ingestion(dataset_name: str, start: date, end: date) -> IngestionResult:
    """Ingest a REE dataset from ``start`` to ``end``, both included."""
    dataset = REE_DATASETS[dataset_name]
    settings = IngestionSettings()
    with ReeClient() as client, connect(WarehouseSettings()) as conn:
        return ingest(
            dataset,
            start,
            end,
            fetch=partial(client.fetch_day, dataset),
            landing_root=settings.landing_zone_path,
            load=partial(load_raw, conn, dataset),
            pause_seconds=settings.request_pause_seconds,
        )


def run_weather_ingestion(start: date, end: date) -> IngestionResult:
    """Ingest the weather of the UTC days from ``start`` to ``end``, both included."""
    settings = IngestionSettings()
    with OpenMeteoClient() as client, connect(WarehouseSettings()) as conn:
        return ingest(
            OPEN_METEO_WEATHER,
            start,
            end,
            fetch=client.fetch_day,
            landing_root=settings.landing_zone_path,
            load=partial(load_raw, conn, OPEN_METEO_WEATHER),
            pause_seconds=settings.request_pause_seconds,
        )


def init_warehouse() -> None:
    """Create the raw schema and tables (idempotent)."""
    with connect(WarehouseSettings()) as conn:
        init_schema(conn)
