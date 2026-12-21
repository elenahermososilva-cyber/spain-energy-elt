"""Daily ingestion of the Open-Meteo weather (8 Spanish cities) into the raw schema.

Orchestration only: the logic lives in the ``energy_pipeline`` package.
"""

from datetime import timedelta

import pendulum
from airflow.sdk import Asset, CronTriggerTimetable, dag, get_current_context, task

from energy_pipeline.assets import asset_uri
from energy_pipeline.datasets import OPEN_METEO_WEATHER
from energy_pipeline.jobs import run_weather_ingestion
from energy_pipeline.scheduling import moment_of_run, window_for_run

TIMEZONE = "Europe/Madrid"
WEATHER_ASSET = Asset(name=OPEN_METEO_WEATHER.raw_table, uri=asset_uri(OPEN_METEO_WEATHER))


@task(retries=3, retry_delay=timedelta(minutes=10), retry_exponential_backoff=True)
def ingest_weather_days() -> int:
    """Ingest the days that correspond to this run. Returns the number of days loaded."""
    context = get_current_context()
    dag_run = context["dag_run"]
    run_at = moment_of_run(dag_run.logical_date, dag_run.run_after)
    start, end = window_for_run(run_at, dag_run.run_type)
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
    ingest_weather_days.override(task_id="weather", outlets=[WEATHER_ASSET])()


ingest_weather()
