-- Raw layer of the warehouse: one row per dataset and day, payload stored as received.
-- Applied by `energy-pipeline init-db` (run by `make db-up`); safe to run any number of times.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.ree_demand (
    _source_date date        PRIMARY KEY,           -- business day of the data
    _ingested_at timestamptz NOT NULL DEFAULT now(), -- used by dbt source freshness
    _source_url  text        NOT NULL,              -- traceability
    payload      jsonb       NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.ree_prices (LIKE raw.ree_demand INCLUDING ALL);

CREATE TABLE IF NOT EXISTS raw.ree_balance (LIKE raw.ree_demand INCLUDING ALL);

-- Weather: one row per UTC day with the 8 locations of the request. The response carries
-- no city names, so the request order is stored next to the untouched payload.
CREATE TABLE IF NOT EXISTS raw.open_meteo_weather (
    LIKE raw.ree_demand INCLUDING ALL,
    _locations   text[]      NOT NULL
);
