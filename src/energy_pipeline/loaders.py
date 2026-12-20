"""Load raw payloads into the Postgres ``raw`` schema, and create that schema."""

from datetime import date
from importlib import resources

import psycopg
from psycopg import sql

from energy_pipeline.clients.base import ApiResponse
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


def init_schema(conn: psycopg.Connection) -> None:
    """Create the ``raw`` schema and its tables if they do not exist."""
    script = resources.files("energy_pipeline").joinpath("sql/init_raw.sql")
    conn.execute(script.read_text(encoding="utf-8"))


def load_raw(conn: psycopg.Connection, dataset: Dataset, day: date, response: ApiResponse) -> None:
    """Insert or replace the row of one day (idempotent)."""
    extra = dict(response.metadata)  # dataset-specific columns, e.g. _locations
    columns = ["_source_date", "_source_url", "payload", *extra]
    values = [day, response.url, response.content.decode("utf-8"), *extra.values()]

    placeholders = [sql.SQL("%s::jsonb" if column == "payload" else "%s") for column in columns]
    updates = [
        sql.SQL("{column} = EXCLUDED.{column}").format(column=sql.Identifier(column))
        for column in columns[1:]
    ]
    query = sql.SQL(
        "INSERT INTO {table} ({columns}) VALUES ({placeholders}) "
        "ON CONFLICT (_source_date) DO UPDATE SET {updates}, _ingested_at = now()"
    ).format(
        table=sql.Identifier("raw", dataset.raw_table),
        columns=sql.SQL(", ").join(map(sql.Identifier, columns)),
        placeholders=sql.SQL(", ").join(placeholders),
        updates=sql.SQL(", ").join(updates),
    )

    with conn.transaction():
        conn.execute(query, values)
