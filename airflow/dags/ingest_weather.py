"""Daily ingestion of the Open-Meteo weather (8 Spanish cities) into the raw schema.

Orchestration only: the logic lives in the ``energy_pipeline`` package.
"""

from datetime import timedelta

import pendulum
from airflow.sdk import CronTriggerTimetable, dag, get_current_context, task

from energy_pipeline.jobs import run_weather_ingestion
from energy_pipeline.scheduling import window_for_run

TIMEZONE = "Europe/Madrid"


@task(retries=3, retry_delay=timedelta(minutes=10), retry_exponential_backoff=True)
def ingest_weather_days() -> int:
    """Ingest the days that correspond to this run. Returns the number of days loaded."""
    context = get_current_context()
    start, end = window_for_run(context["logical_date"], context["dag_run"].run_type)
    return len(run_weather_ingestion(start, end).loaded)


@dag(
    dag_id="ingest_weather",
    schedule=CronTriggerTimetable("30 12 * * *", timezone=TIMEZONE),
    start_date=pendulum.datetime(2024, 1, 1, tz=TIMEZONE),
    catchup=False,  # history is loaded with explicit backfills (`make backfill DAG=ingest_weather`)
    # One run at a time: the free API allows ~5,000 location-calls per hour and each day
    # costs 8 (one per city).
    max_active_runs=1,
    tags=["ingestion", "open-meteo"],
    doc_md=__doc__,
)
def ingest_weather() -> None:
    ingest_weather_days.override(task_id="weather")()


ingest_weather()
