"""CLI wiring, with the API client and the database replaced by fakes."""

from contextlib import nullcontext

import pytest
from typer.testing import CliRunner

from energy_pipeline import cli, jobs
from energy_pipeline.clients.ree import ApiResponse

runner = CliRunner()


class FakeReeClient:
    def __enter__(self):
        return self

    def __exit__(self, *exc_info) -> None:
        pass

    def fetch_day(self, dataset, day):
        return ApiResponse(url="https://example.test", content=b"{}")


@pytest.fixture
def loaded(monkeypatch, tmp_path) -> list:
    days: list = []
    monkeypatch.setenv("WAREHOUSE_PASSWORD", "test")
    monkeypatch.setenv("LANDING_ZONE_PATH", str(tmp_path))
    monkeypatch.setenv("REQUEST_PAUSE_SECONDS", "0")
    monkeypatch.setattr(jobs, "ReeClient", FakeReeClient)
    monkeypatch.setattr(jobs, "connect", lambda settings: nullcontext())
    monkeypatch.setattr(jobs, "load_raw", lambda conn, dataset, day, *args: days.append(day))
    return days


def test_ingest_end_defaults_to_start(loaded) -> None:
    result = runner.invoke(cli.app, ["ingest", "ree", "demand", "--start", "2024-01-15"])

    assert result.exit_code == 0, result.output
    assert "1 day(s) loaded" in result.output
    assert len(loaded) == 1


@pytest.mark.parametrize(
    "args",
    [
        ["ingest", "ree", "demand", "--start", "2024-01-02", "--end", "2024-01-01"],
        ["ingest", "ree", "unknown", "--start", "2024-01-01"],
        ["ingest", "ree", "demand", "--start", "15/01/2024"],
    ],
    ids=["inverted-range", "unknown-dataset", "bad-date"],
)
def test_ingest_rejects_invalid_arguments(loaded, args) -> None:
    result = runner.invoke(cli.app, args)

    assert result.exit_code == 2
    assert loaded == []
