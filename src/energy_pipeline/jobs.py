"""Ready-to-run ingestion jobs: build the client and connection from the settings.

Both the CLI and the Airflow DAG call these, so they behave the same way.
"""

from datetime import date
from functools import partial

from energy_pipeline.clients.ree import ReeClient
from energy_pipeline.config import IngestionSettings, WarehouseSettings
from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.loaders import connect, load_raw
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
            client=client,
            landing_root=settings.landing_zone_path,
            load=partial(load_raw, conn, dataset),
            pause_seconds=settings.request_pause_seconds,
        )
