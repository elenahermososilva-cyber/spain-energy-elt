# 0004. Weather ingestion: one request per day for all cities, order kept in `_locations`

Status: accepted (milestone M5a)

## Context

Open-Meteo answers a request for several locations with a list in request order and **without
city names**. Its free tier limits usage (600 location-calls per minute, about 5,000 per hour)
and every location counts as one call. The data is partitioned by UTC day (see the
[data contract](../data-contract.md)).

## Decision

- One request per UTC day with the 8 cities: one landing file and one `raw` row per day, as for
  REE, so the same pipeline and loader are reused.
- The request order is stored in an extra raw column, `_locations text[]`. The response body
  stays untouched; dbt maps list positions to city keys using that column.
- The weather DAG runs at 12:30 (after the REE one), ingests the same D-2 plus 7-day window,
  and allows **one active run**: a backfill does a day at a time to stay under the API limits.
- Loading two years of history takes two batches (about 2,900 units each) with a pause between
  them.

## Alternatives considered

- **One request per city**: city names would be explicit, but it needs a different raw key and
  landing layout, with the same number of API calls.
- **A dbt seed with the position of each city**: two places to keep in sync, and a silent
  mistake if either changes.
- **Rewrite the response adding city names**: the raw layer would no longer be what the API sent.

## Consequences

- Changing the list of cities in `locations.py` changes the request: days already loaded keep
  their own `_locations`, so history stays interpretable.
- A new raw column is needed for each dataset-specific piece of metadata; the loader supports
  extra columns through `ApiResponse.metadata`.
- The `raw` tables are created by `energy-pipeline init-db` (run by `make db-up`) instead of the
  database container's start-up scripts, so new tables also reach an existing warehouse.
