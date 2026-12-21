"""Daily ingestion of the REE datasets into the landing zone and the raw schema.

Orchestration only: the logic lives in the ``energy_pipeline`` package.
"""

from datetime import timedelta

import pendulum
from airflow.sdk import Asset, CronTriggerTimetable, dag, get_current_context, task

from energy_pipeline.assets import asset_uri
from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.jobs import run_ree_ingestion
from energy_pipeline.scheduling import moment_of_run, require_data, window_for_run

TIMEZONE = "Europe/Madrid"


@task(retries=3, retry_delay=timedelta(minutes=10), retry_exponential_backoff=True)
def ingest_dataset(dataset_name: str) -> int:
    """Ingest the days that correspond to this run. Returns the number of days loaded."""
    context = get_current_context()
    dag_run = context["dag_run"]
    run_at = moment_of_run(dag_run.logical_date, dag_run.run_after)
    start, end = window_for_run(run_at, dag_run.run_type)
    result = run_ree_ingestion(dataset_name, start, end)
    require_data(result, end)
    return len(result.loaded)


@dag(
    schedule=CronTriggerTimetable("0 12 * * *", timezone=TIMEZONE),
    start_date=pendulum.datetime(2024, 1, 1, tz=TIMEZONE),
    catchup=False,  # history is loaded with explicit backfills (`make backfill`)
    max_active_runs=2,  # be gentle with the API
    tags=["ingestion", "ree"],
    doc_md=__doc__,
)
def ingest_ree() -> None:
    # One independent task per dataset: a failure in one does not block the others.
    for name, dataset in REE_DATASETS.items():
        # The outlet announces "this raw table was updated": it is what triggers dbt.
        asset = Asset(name=dataset.raw_table, uri=asset_uri(dataset))
        ingest_dataset.override(task_id=name, outlets=[asset])(name)


ingest_ree()
