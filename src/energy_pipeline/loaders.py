"""Load raw payloads into the Postgres ``raw`` schema."""

from datetime import date

import psycopg
from psycopg import sql

from energy_pipeline.config import WarehouseSettings
from energy_pipeline.datasets import Dataset


def connect(settings: WarehouseSettings) -> psycopg.Connection:
    """Open a connection in autocommit mode: each ``load_raw`` call commits on its own."""
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.db,
        user=settings.user,
        password=settings.password.get_secret_value(),
        connect_timeout=10,
        autocommit=True,
    )


def load_raw(
    conn: psycopg.Connection, dataset: Dataset, day: date, content: bytes, source_url: str
) -> None:
    """Insert or replace the row of one day (idempotent)."""
    query = sql.SQL(
        """
        INSERT INTO {table} (_source_date, _source_url, payload)
        VALUES (%s, %s, %s::jsonb)
        ON CONFLICT (_source_date) DO UPDATE
        SET payload = EXCLUDED.payload,
            _source_url = EXCLUDED._source_url,
            _ingested_at = now()
        """
    ).format(table=sql.Identifier("raw", dataset.raw_table))

    with conn.transaction():
        conn.execute(query, (day, source_url, content.decode("utf-8")))
