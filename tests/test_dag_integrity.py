"""Every DAG file imports cleanly and follows the project rules.

Needs Airflow, which is not installed locally: run it with `make test-dags`.
"""

from pathlib import Path

import pytest

pytest.importorskip("airflow.sdk")

from airflow.dag_processing.dagbag import DagBag  # noqa: E402

DAGS_DIR = Path(__file__).resolve().parent.parent / "dags"


@pytest.fixture(scope="module")
def dagbag() -> DagBag:
    return DagBag(dag_folder=str(DAGS_DIR))  # examples are disabled in docker-compose.yml


def test_no_import_errors(dagbag) -> None:
    assert dagbag.import_errors == {}
    assert dagbag.dags, "no DAGs found"


def test_every_dag_has_tags_and_retries(dagbag) -> None:
    for dag in dagbag.dags.values():
        assert dag.tags, f"{dag.dag_id} has no tags"
        for task in dag.tasks:
            assert task.retries > 0, f"{dag.dag_id}.{task.task_id} has no retries"


def test_ree_dag_has_one_task_per_dataset(dagbag) -> None:
    dag = dagbag.dags["ingest_ree"]

    assert sorted(dag.task_ids) == ["balance", "demand", "prices"]
    assert not dag.catchup


def test_weather_dag_runs_one_at_a_time_to_respect_the_api_limits(dagbag) -> None:
    dag = dagbag.dags["ingest_weather"]

    assert dag.task_ids == ["weather"]
    assert dag.max_active_runs == 1
    assert not dag.catchup


def test_dbt_dag_waits_for_every_raw_table(dagbag) -> None:
    dag = dagbag.dags["dbt_build"]

    ingested = {
        outlet.name
        for name in ("ingest_ree", "ingest_weather")
        for task in dagbag.dags[name].tasks
        for outlet in task.outlets
    }

    assert ingested == {"ree_demand", "ree_prices", "ree_balance", "open_meteo_weather"}
    assert dag.max_active_runs == 1
    assert not dag.catchup


def test_dbt_dag_follows_the_model_dependencies(dagbag) -> None:
    dag = dagbag.dags["dbt_build"]

    mart = dag.get_task("dbt.fct_energy_daily.run")
    staging = dag.get_task("dbt.stg_ree__demand.test")

    assert "dbt.int_energy_hourly_joined.test" in mart.upstream_task_ids
    assert "dbt.stg_ree__demand.run" in staging.upstream_task_ids
    assert dag.get_task("dbt_source_freshness").upstream_task_ids
