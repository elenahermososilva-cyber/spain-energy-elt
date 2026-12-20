# 0005. Marts: hourly grain, daily rollup and incremental delete+insert

Status: accepted (milestone M5b)

## Context

The three sources arrive at different grains and times: demand and prices hourly (prices can
be quarter-hourly), generation daily, weather hourly but partitioned by UTC day. Publication
also differs: demand and generation at D-2, prices at D+1, weather at D-2. The marts must
join them without losing rows when one source is late, and must not recompute two years of
history on every run.

## Decision

- **Hourly is the common grain.** Prices are averaged to the hour in `int_prices_aggregated`
  (whatever their original granularity); the weather of the 8 cities is averaged into one
  series weighted by population (`int_weather_weighted`, seed `weather_locations`).
- **Demand drives the join.** `int_energy_hourly_joined` left joins prices and weather to the
  hours of demand: a late source leaves nulls, never drops a row.
- **Two incremental facts**: `fct_energy_hourly` (key: hour) and `fct_energy_daily` (key: local
  day, which also adds the daily generation mix). Strategy `delete+insert`: each run deletes
  and re-inserts the last `lookback_days` (8) days, then adds the new ones. The window is one
  day wider than the 7-day look-back of the ingestion, so anything the ingestion refreshes is
  also refreshed in the marts.
- **`*_hours` counters** (`demand_hours`, `price_hours`, `weather_hours`) in the daily fact say
  how many hours each average is based on. A test requires `demand_hours = hours_in_day`.
- Generation stays daily (that is how REE publishes it) in `fct_generation_daily`, long
  format, with `dim_technology` (a seed, with the renewable flag) and `dim_date`.

## Alternatives considered

- **`merge` strategy**: also idempotent, but it is not the simplest on Postgres and it updates
  row by row; `delete+insert` is one delete and one insert.
- **Full refresh (`table`) for the facts**: simplest, and fine at this size (about 17,000
  hourly rows), but it would not show incremental modelling nor scale to more years. It stays
  available with `dbt build --full-refresh`.
- **Spread generation over the hours** to have one hourly fact: it would invent data. Daily
  values stay daily.
- **Weight the weather by installed solar or wind capacity**: more meaningful for generation,
  but it needs another data source; population is a documented, simple proxy.

## Consequences

- A change older than 8 days (for example an API correction) is not picked up until a
  `--full-refresh`.
- The newest local day may have fewer weather hours than demand hours, because the weather is
  cut by UTC day; consumers must check `weather_hours` before trusting its averages.
- The incremental logic is only correct if the filter keeps matching the unique key: a second
  run was checked to reinsert exactly the window (216 hourly rows for 9 days) with no duplicates.
