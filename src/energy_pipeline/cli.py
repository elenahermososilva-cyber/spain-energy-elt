"""Command line interface: ``energy-pipeline ingest ree demand --start 2024-01-01``."""

import logging
from datetime import datetime
from enum import StrEnum
from functools import partial
from typing import Annotated

import typer

from energy_pipeline.clients.ree import ReeClient
from energy_pipeline.config import IngestionSettings, WarehouseSettings
from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.loaders import connect, load_raw
from energy_pipeline.pipeline import ingest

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

    settings = IngestionSettings()
    selected = REE_DATASETS[dataset.value]
    with ReeClient() as client, connect(WarehouseSettings()) as conn:
        result = ingest(
            selected,
            first_day,
            last_day,
            client=client,
            landing_root=settings.landing_zone_path,
            load=partial(load_raw, conn, selected),
            pause_seconds=settings.request_pause_seconds,
        )

    typer.echo(
        f"{source.value}/{selected.name}: {len(result.loaded)} day(s) loaded, "
        f"{len(result.no_data)} without data"
    )
