"""Loader tests against the real warehouse (``make db-up`` first).

Everything happens inside a transaction that is rolled back, so the data already in
the warehouse is never modified.
"""

from collections.abc import Iterator
from datetime import date

import psycopg
import pytest

from energy_pipeline.clients.base import ApiResponse
from energy_pipeline.config import WarehouseSettings
from energy_pipeline.datasets import OPEN_METEO_WEATHER, REE_DATASETS
from energy_pipeline.loaders import connect, init_schema, load_raw

pytestmark = pytest.mark.integration

DAY = date(1900, 1, 1)  # no real data can exist for this day


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    with connect(WarehouseSettings()) as connection:
        connection.autocommit = False
        init_schema(connection)
        yield connection
        connection.rollback()


def response(version: int) -> ApiResponse:
    return ApiResponse(url=f"https://example.test/{version}", content=b'{"version": %d}' % version)


@pytest.mark.parametrize("name", list(REE_DATASETS))
def test_loading_a_day_twice_replaces_it(conn, name) -> None:
    dataset = REE_DATASETS[name]

    load_raw(conn, dataset, DAY, response(1))
    load_raw(conn, dataset, DAY, response(2))

    rows = conn.execute(
        f"SELECT payload, _source_url FROM raw.{dataset.raw_table} WHERE _source_date = %s",
        (DAY,),
    ).fetchall()
    assert rows == [({"version": 2}, "https://example.test/2")]


def test_weather_rows_keep_the_order_of_the_locations(conn) -> None:
    def weather(version: int, locations: list[str]) -> ApiResponse:
        base = response(version)
        return ApiResponse(base.url, base.content, {"_locations": locations})

    load_raw(conn, OPEN_METEO_WEATHER, DAY, weather(1, ["madrid", "bilbao"]))
    load_raw(conn, OPEN_METEO_WEATHER, DAY, weather(2, ["madrid", "sevilla"]))

    rows = conn.execute(
        "SELECT payload, _locations FROM raw.open_meteo_weather WHERE _source_date = %s", (DAY,)
    ).fetchall()
    assert rows == [({"version": 2}, ["madrid", "sevilla"])]


def test_init_schema_can_run_twice(conn) -> None:
    init_schema(conn)
    init_schema(conn)
