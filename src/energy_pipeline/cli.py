"""Command line interface.

energy-pipeline init-db
energy-pipeline ingest ree demand --start 2024-01-01 --end 2024-01-07
energy-pipeline ingest weather --start 2024-01-01
"""

import logging
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

import typer

from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.jobs import init_warehouse, run_ree_ingestion, run_weather_ingestion
from energy_pipeline.pipeline import IngestionResult

app = typer.Typer(no_args_is_help=True, add_completion=False)
ingest_app = typer.Typer(no_args_is_help=True, help="Download data and load it into the warehouse.")
app.add_typer(ingest_app, name="ingest")

ReeDatasetName = StrEnum("ReeDatasetName", {name.upper(): name for name in REE_DATASETS})

Start = Annotated[datetime, typer.Option(formats=["%Y-%m-%d"], help="First day, YYYY-MM-DD.")]
End = Annotated[
    datetime | None,
    typer.Option(formats=["%Y-%m-%d"], help="Last day, YYYY-MM-DD (default: same as --start)."),
]


@app.callback()
def main() -> None:
    """Ingestion for the spain-energy-elt pipeline."""


@app.command("init-db")
def init_db_command() -> None:
    """Create the raw schema and tables in the warehouse (safe to repeat)."""
    init_warehouse()
    typer.echo("raw schema is ready")


@ingest_app.command("ree")
def ingest_ree_command(dataset: ReeDatasetName, start: Start, end: End = None) -> None:
    """Ingest a REE dataset (local Europe/Madrid days)."""
    first_day, last_day = _day_range(start, end)
    result = run_ree_ingestion(dataset.value, first_day, last_day)
    _report(f"ree/{dataset.value}", result)


@ingest_app.command("weather")
def ingest_weather_command(start: Start, end: End = None) -> None:
    """Ingest Open-Meteo weather for the 8 locations (UTC days)."""
    first_day, last_day = _day_range(start, end)
    result = run_weather_ingestion(first_day, last_day)
    _report("open_meteo/weather", result)


def _day_range(start: datetime, end: datetime | None) -> tuple[date, date]:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    first_day = start.date()
    last_day = end.date() if end else first_day
    if last_day < first_day:
        raise typer.BadParameter("--end must not be before --start")
    return first_day, last_day


def _report(name: str, result: IngestionResult) -> None:
    typer.echo(f"{name}: {len(result.loaded)} day(s) loaded, {len(result.no_data)} without data")
