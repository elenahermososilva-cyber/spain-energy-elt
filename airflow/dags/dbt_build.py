"""Build the dbt project (seeds, models and their tests) when fresh raw data has arrived.

Scheduled on Assets, not on a clock: it runs once *every* raw table (3 from REE, 1 from
Open-Meteo) has been updated since its last run. Cosmos renders the dbt project as Airflow
tasks (one per seed and model, each followed by its tests), so the graph, the logs and the
retries of Airflow work at model level. dbt itself runs from its own virtual environment.

To rebuild the incremental marts from scratch after loading history, run
`make dbt-full-refresh`.
"""

import os
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Asset, AssetAll
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import InvocationMode, TestBehavior

from energy_pipeline.assets import ALL_DATASETS, asset_uri

DBT_EXECUTABLE = "/opt/dbt_venv/bin/dbt"
DBT_PROJECT = Path("/opt/airflow/dbt/energy")
# Cosmos starts dbt with a reduced environment, so what dbt needs is passed on explicitly:
# where the packages installed in the image are, and where it may write.
DBT_ENV = {
    name: os.environ[name]
    for name in ("DBT_PACKAGES_INSTALL_PATH", "DBT_TARGET_PATH", "DBT_LOG_PATH")
    if name in os.environ
}
RAW_TABLES = [Asset(name=d.raw_table, uri=asset_uri(d)) for d in ALL_DATASETS]

with DAG(
    dag_id="dbt_build",
    schedule=AssetAll(*RAW_TABLES),
    start_date=pendulum.datetime(2024, 1, 1, tz="Europe/Madrid"),
    catchup=False,
    max_active_runs=1,  # two builds on the same tables at once would fight over them
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
    tags=["dbt", "transformation"],
    doc_md=__doc__,
):
    transform = DbtTaskGroup(
        group_id="dbt",
        # partial_parse off: the cache dbt leaves in the mounted project (target/) comes from
        # the machine that ran dbt last, with its own absolute paths.
        project_config=ProjectConfig(DBT_PROJECT, env_vars=DBT_ENV, partial_parse=False),
        # The profile reads the warehouse settings from environment variables.
        profile_config=ProfileConfig(
            profile_name="energy",
            target_name="dev",
            profiles_yml_filepath=DBT_PROJECT / "profiles.yml",
        ),
        # SUBPROCESS: dbt is not importable from Airflow's Python, so it is run as a command.
        execution_config=ExecutionConfig(
            dbt_executable_path=DBT_EXECUTABLE, invocation_mode=InvocationMode.SUBPROCESS
        ),
        render_config=RenderConfig(
            dbt_executable_path=DBT_EXECUTABLE,
            invocation_mode=InvocationMode.SUBPROCESS,
            dbt_deps=False,  # packages are baked into the image
            test_behavior=TestBehavior.AFTER_EACH,
        ),
        operator_args={"install_deps": False},
    )

    freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT_EXECUTABLE} source freshness",
    )

    transform >> freshness
