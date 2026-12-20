"""Loader tests against the real warehouse (``make db-up`` first).

Everything happens inside a transaction that is rolled back, so the data already in
the warehouse is never modified.
"""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import psycopg
import pytest

from energy_pipeline.config import WarehouseSettings
from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.loaders import connect, load_raw

pytestmark = pytest.mark.integration

INIT_SQL = Path(__file__).parent.parent / "sql" / "init_raw.sql"
DAY = date(1900, 1, 1)  # no real data can exist for this day


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    with connect(WarehouseSettings()) as connection:
        connection.autocommit = False
        connection.execute(INIT_SQL.read_text(encoding="utf-8"))
        yield connection
        connection.rollback()


@pytest.mark.parametrize("name", list(REE_DATASETS))
def test_loading_a_day_twice_replaces_it(conn, name) -> None:
    dataset = REE_DATASETS[name]

    load_raw(conn, dataset, DAY, b'{"version": 1}', "https://example.test/1")
    load_raw(conn, dataset, DAY, b'{"version": 2}', "https://example.test/2")

    rows = conn.execute(
        f"SELECT payload, _source_url FROM raw.{dataset.raw_table} WHERE _source_date = %s",
        (DAY,),
    ).fetchall()
    assert rows == [({"version": 2}, "https://example.test/2")]
