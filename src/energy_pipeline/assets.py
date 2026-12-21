"""Identity of the data the pipeline produces, for Airflow's data-aware scheduling.

An Airflow *Asset* is a named piece of data; a task that writes it declares it as an outlet,
and a DAG can be scheduled on it. The URI is only an identifier (Airflow never connects to
it), so it is built here, without Airflow, and unit-tested.
"""

from energy_pipeline.datasets import OPEN_METEO_WEATHER, REE_DATASETS, Dataset

ALL_DATASETS: tuple[Dataset, ...] = (*REE_DATASETS.values(), OPEN_METEO_WEATHER)


def asset_uri(dataset: Dataset) -> str:
    """URI of the raw table that holds ``dataset``, e.g. ``postgres://warehouse/energy/raw/ree_demand``."""
    return f"postgres://warehouse/energy/raw/{dataset.raw_table}"
