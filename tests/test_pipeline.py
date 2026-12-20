"""Pipeline orchestration, with a fake client and loader (no network, no database)."""

from datetime import date

import pytest

from energy_pipeline.clients.ree import ApiResponse, ReeNoDataError
from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.pipeline import date_range, ingest

DEMAND = REE_DATASETS["demand"]


class FakeClient:
    def __init__(self, days_without_data: set[date]) -> None:
        self.days_without_data = days_without_data

    def fetch_day(self, dataset, day: date) -> ApiResponse:
        if day in self.days_without_data:
            raise ReeNoDataError("no data")
        return ApiResponse(url=f"https://example.test/{day}", content=b"{}")


def test_date_range_includes_both_ends_and_leap_day() -> None:
    assert date_range(date(2024, 2, 28), date(2024, 3, 1)) == [
        date(2024, 2, 28),
        date(2024, 2, 29),
        date(2024, 3, 1),
    ]


def test_date_range_rejects_inverted_ranges() -> None:
    with pytest.raises(ValueError, match="before start"):
        date_range(date(2024, 1, 2), date(2024, 1, 1))


def test_ingest_lands_and_loads_each_day_and_skips_days_without_data(tmp_path) -> None:
    loaded: list[date] = []

    result = ingest(
        DEMAND,
        date(2024, 1, 1),
        date(2024, 1, 3),
        client=FakeClient(days_without_data={date(2024, 1, 2)}),
        landing_root=tmp_path,
        load=lambda day, content, url: loaded.append(day),
        pause_seconds=0,
    )

    assert loaded == result.loaded == [date(2024, 1, 1), date(2024, 1, 3)]
    assert result.no_data == [date(2024, 1, 2)]
    assert sorted(path.name for path in tmp_path.rglob("*.json")) == [
        "date=2024-01-01.json",
        "date=2024-01-03.json",
    ]
