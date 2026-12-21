"""Developer scripts with logic worth testing."""

import importlib.util
from datetime import date
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def test_backfill_run_dates_are_shifted_by_the_publication_lag() -> None:
    command = load("backfill").backfill_command("ingest_ree", date(2024, 2, 28), date(2024, 2, 29))

    assert option(command, "--from-date") == "2024-03-01T00:00:00"
    assert option(command, "--to-date") == "2024-03-02T23:59:59"
    assert option(command, "--max-active-runs") == "3"


def test_weather_backfill_starts_one_day_earlier_and_runs_one_at_a_time() -> None:
    command = load("backfill").backfill_command(
        "ingest_weather", date(2024, 2, 28), date(2024, 2, 29)
    )

    assert option(command, "--from-date") == "2024-02-29T00:00:00"
    assert option(command, "--max-active-runs") == "1"


def test_backfill_rejects_inverted_ranges() -> None:
    with pytest.raises(ValueError, match="before FROM"):
        load("backfill").backfill_command("ingest_ree", date(2024, 1, 2), date(2024, 1, 1))


def test_env_file_is_completed_without_touching_existing_values() -> None:
    example = "WAREHOUSE_PASSWORD=change-me\nAIRFLOW_JWT_SECRET=\n# comment\n"

    result = load("init_env").complete(example, "WAREHOUSE_PASSWORD=mine\n")

    values = dict(line.split("=", 1) for line in result.splitlines())
    assert values["WAREHOUSE_PASSWORD"] == "mine"
    assert len(values["AIRFLOW_JWT_SECRET"]) == 64
    assert load("init_env").complete(example, result) == result  # idempotent


def test_every_fixture_to_load_in_ci_exists_and_demand_has_its_balance() -> None:
    module = load("load_fixtures")

    for _, _, filename in module.FIXTURES:
        assert (module.FIXTURES_DIR / filename).is_file(), filename

    days = {
        table: {day for dataset, day, _ in module.FIXTURES if dataset.raw_table == table}
        for table in ("ree_demand", "ree_balance")
    }
    # The dbt reconciliation test needs both datasets for every day.
    assert days["ree_demand"] == days["ree_balance"]
