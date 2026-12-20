"""CLI wiring, with the API clients and the database replaced by fakes."""

from contextlib import nullcontext

import pytest
from typer.testing import CliRunner

from energy_pipeline import cli, jobs
from energy_pipeline.clients.base import ApiResponse

runner = CliRunner()


class FakeClient:
    def __enter__(self):
        return self

    def __exit__(self, *exc_info) -> None:
        pass

    def fetch_day(self, *args):  # REE passes (dataset, day); Open-Meteo passes (day,)
        return ApiResponse(url="https://example.test", content=b"{}")


@pytest.fixture
def loaded(monkeypatch, tmp_path) -> list:
    days: list = []
    monkeypatch.setenv("WAREHOUSE_PASSWORD", "test")
    monkeypatch.setenv("LANDING_ZONE_PATH", str(tmp_path))
    monkeypatch.setenv("REQUEST_PAUSE_SECONDS", "0")
    monkeypatch.setattr(jobs, "ReeClient", FakeClient)
    monkeypatch.setattr(jobs, "OpenMeteoClient", FakeClient)
    monkeypatch.setattr(jobs, "connect", lambda settings: nullcontext())
    monkeypatch.setattr(jobs, "load_raw", lambda conn, dataset, day, response: days.append(day))
    return days


def test_ingest_ree_end_defaults_to_start(loaded) -> None:
    result = runner.invoke(cli.app, ["ingest", "ree", "demand", "--start", "2024-01-15"])

    assert result.exit_code == 0, result.output
    assert "ree/demand: 1 day(s) loaded" in result.output
    assert len(loaded) == 1


def test_ingest_weather_covers_the_whole_range(loaded) -> None:
    args = ["ingest", "weather", "--start", "2024-01-15", "--end", "2024-01-17"]

    result = runner.invoke(cli.app, args)

    assert result.exit_code == 0, result.output
    assert "open_meteo/weather: 3 day(s) loaded" in result.output
    assert len(loaded) == 3


def test_init_db_creates_the_schema(monkeypatch) -> None:
    calls: list = []
    monkeypatch.setattr(cli, "init_warehouse", lambda: calls.append("init"))

    result = runner.invoke(cli.app, ["init-db"])

    assert result.exit_code == 0, result.output
    assert calls == ["init"]


@pytest.mark.parametrize(
    "args",
    [
        ["ingest", "ree", "demand", "--start", "2024-01-02", "--end", "2024-01-01"],
        ["ingest", "weather", "--start", "2024-01-02", "--end", "2024-01-01"],
        ["ingest", "ree", "unknown", "--start", "2024-01-01"],
        ["ingest", "ree", "demand", "--start", "15/01/2024"],
    ],
    ids=["inverted-ree-range", "inverted-weather-range", "unknown-dataset", "bad-date"],
)
def test_ingest_rejects_invalid_arguments(loaded, args) -> None:
    result = runner.invoke(cli.app, args)

    assert result.exit_code == 2
    assert loaded == []
