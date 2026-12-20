"""Command line interface: ``energy-pipeline ingest ree demand --start 2024-01-01``."""

import logging
from datetime import datetime
from enum import StrEnum
from typing import Annotated

import typer

from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.jobs import run_ree_ingestion

app = typer.Typer(no_args_is_help=True, add_completion=False)


class Source(StrEnum):
    REE = "ree"


DatasetName = StrEnum("DatasetName", {name.upper(): name for name in REE_DATASETS})

Day = typer.Option(formats=["%Y-%m-%d"], help="Day as YYYY-MM-DD.")


@app.callback()
def main() -> None:
    """Ingestion for the spain-energy-elt pipeline."""


@app.command("ingest")
def ingest_command(
    source: Source,
    dataset: DatasetName,
    start: Annotated[datetime, Day],
    end: Annotated[datetime | None, Day] = None,
) -> None:
    """Ingest a dataset from START to END (both included; END defaults to START)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    first_day = start.date()
    last_day = end.date() if end else first_day
    if last_day < first_day:
        raise typer.BadParameter("--end must not be before --start")

    result = run_ree_ingestion(dataset.value, first_day, last_day)

    typer.echo(
        f"{source.value}/{dataset.value}: {len(result.loaded)} day(s) loaded, "
        f"{len(result.no_data)} without data"
    )
