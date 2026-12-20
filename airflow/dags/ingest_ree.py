"""Daily ingestion of the REE datasets into the landing zone and the raw schema.

Orchestration only: the logic lives in the ``energy_pipeline`` package.
"""

from datetime import timedelta

import pendulum
from airflow.sdk import CronTriggerTimetable, dag, get_current_context, task

from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.jobs import run_ree_ingestion
from energy_pipeline.scheduling import LOOKBACK_DAYS, ingestion_window, require_data

TIMEZONE = "Europe/Madrid"


@task(retries=3, retry_delay=timedelta(minutes=10), retry_exponential_backoff=True)
def ingest_dataset(dataset_name: str) -> int:
    """Ingest the days that correspond to this run. Returns the number of days loaded."""
    context = get_current_context()
    # A backfill covers every day anyway: re-reading the previous week in each run
    # would request the same data eight times.
    is_backfill = context["dag_run"].run_type == "backfill"
    start, end = ingestion_window(
        context["logical_date"], lookback_days=0 if is_backfill else LOOKBACK_DAYS
    )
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
    for name in REE_DATASETS:
        ingest_dataset.override(task_id=name)(name)


ingest_ree()
