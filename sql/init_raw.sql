-- Raw layer of the warehouse: one row per dataset and day, payload stored as received.
-- Runs automatically when the warehouse volume is created, and is safe to re-run.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.ree_demand (
    _source_date date        PRIMARY KEY,           -- business day of the data
    _ingested_at timestamptz NOT NULL DEFAULT now(), -- used by dbt source freshness
    _source_url  text        NOT NULL,              -- traceability
    payload      jsonb       NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.ree_prices (LIKE raw.ree_demand INCLUDING ALL);

CREATE TABLE IF NOT EXISTS raw.ree_balance (LIKE raw.ree_demand INCLUDING ALL);
