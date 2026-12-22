# Architecture

This page goes deeper than the [README](../README.md): how data moves, which component owns
which responsibility, how the pipeline recovers from failures and where each guarantee is
enforced. Every decision linked here has its own [ADR](adr/README.md).

## End to end

```mermaid
flowchart LR
    subgraph Sources
        REE[REE REData API<br/>demand · prices · balance]
        OM[Open-Meteo API<br/>weather, 8 cities]
    end

    subgraph Airflow
        IR[ingest_ree<br/>daily 12:00]
        IW[ingest_weather<br/>daily 12:30]
        DB[dbt_build<br/>one task per model]
    end

    subgraph Storage
        LZ[(Landing zone<br/>data/raw/…/date=YYYY-MM-DD.json)]
        RAW[(Postgres raw<br/>JSONB per day)]
        WH[(Postgres<br/>staging · intermediate · marts)]
    end

    REE --> IR
    OM --> IW
    IR --> LZ
    IW --> LZ
    IR --> RAW
    IW --> RAW
    RAW -. 4 Assets, all fresh .-> DB
    DB --> WH
    RAW --> WH
```

Two ingestion DAGs write; one transformation DAG reads. They never call each other: the only
link is the data (see [Scheduling](#scheduling-by-data-not-by-clock)).

## Layers

| Layer | Schema | Built by | Materialization | Contract |
|---|---|---|---|---|
| Landing zone | files in `data/raw/` | Python ingestion | JSON file per dataset and day | The untouched API response |
| Raw | `raw` | Python ingestion | One table per dataset, key `_source_date` | Response as JSONB plus `_ingested_at`, `_source_url` |
| Staging | `staging` | dbt | View | One typed model per source entity; timestamps are exact instants |
| Intermediate | `intermediate` | dbt | View | Joins and aggregations: prices to hours, weather weighted across cities, generation pivoted |
| Marts | `marts` | dbt | Table (the two energy facts are incremental) | Facts and dimensions ready for analysis |

Raw keeps exactly what the API said, so any model can be rebuilt from it without calling the
API again. Everything downstream is disposable and reproducible with `make dbt-full-refresh`.

## Marts

```mermaid
flowchart LR
    STG1[stg_ree__demand] --> J[int_energy_hourly_joined]
    STG2[stg_ree__prices] --> P[int_prices_aggregated] --> J
    STG3[stg_open_meteo__weather_hourly] --> W[int_weather_weighted] --> J
    SEED1[(weather_locations)] --> W
    J --> H[fct_energy_hourly]
    J --> D[fct_energy_daily]
    STG4[stg_ree__balance] --> G[int_generation_pivoted] --> D
    STG4 --> FG[fct_generation_daily]
    SEED2[(technologies)] --> DT[dim_technology] --> FG
    DD[dim_date]
```

- `fct_energy_hourly`: one row per hour, with demand, prices and weather. Demand drives the
  joins, so a missing price or weather record shows up as a null, never as a lost row.
- `fct_energy_daily`: one row per Madrid day, built from the hourly join and the pivoted
  generation balance, with `*_hours` counters that say how complete the
  day is, so a partial day is visible instead of looking like a low-demand day.
- `fct_generation_daily`: generation per technology and day, with `dim_technology` telling
  whether a technology is renewable.
- Choices and trade-offs: [ADR 0005](adr/0005-marts-grain-and-incremental-strategy.md).

## Scheduling by data, not by clock

```mermaid
sequenceDiagram
    participant IR as ingest_ree
    participant IW as ingest_weather
    participant A as Airflow scheduler
    participant D as dbt_build

    IR->>A: updates 3 Assets (demand, prices, balance)
    Note over A: waiting, weather has not arrived
    IW->>A: updates the weather Asset
    Note over A: all 4 Assets updated
    A->>D: starts a run
    D->>D: seeds, models and tests, one task each
    D->>D: source freshness check
```

`dbt_build` is scheduled on the four raw tables together (`AssetAll`). If weather fails or is
late, dbt does not run on half the inputs; when it finally arrives, the transformation starts
by itself. No sensor, no fixed delay, no guessing when the APIs are done
([ADR 0006](adr/0006-dbt-in-airflow-with-assets-and-cosmos.md)).

Cosmos renders the dbt project as one Airflow task per seed and model, each followed by its
tests, so a failed test stops only what depends on it and can be retried alone:

![dbt_build graph in Airflow](images/airflow-dbt-build.png)

## Time

Spain has 23-hour and 25-hour days, REE publishes in local time and Open-Meteo in UTC. The
warehouse stores exact instants (`timestamptz`) and derives the Madrid calendar day from them;
a dbt test compares the hours of every day against what the time zone rules say
([ADR 0003](adr/0003-timestamps-as-instants.md)). Since 2025 spot prices come in 15-minute
periods; they are averaged to hours in `int_prices_aggregated`.

## Failure and recovery

| What goes wrong | What happens |
|---|---|
| An API call fails or times out | The task retries 3 times with exponential backoff; the other datasets are not affected |
| The API has no data for a day yet (HTTP 502) | The day is skipped and never overwrites what is stored; the next run picks it up |
| REE revises a past day | Every run re-reads the last 7 days, and the marts recompute the last 8 |
| A run is repeated or overlaps another | Upserts by date make it harmless; landing files use unique temporary names so concurrent runs cannot corrupt each other |
| History must be loaded | `make backfill` through Airflow, then `make dbt-full-refresh` |
| A dbt test fails | The dependent models do not build; data already published stays as it was |
| A model changes | `make dbt-full-refresh` rebuilds the incremental marts from raw |

## Quality gates

| Where | What runs | Stops |
|---|---|---|
| Local commit | pre-commit: formatting, ruff, `uv.lock` in sync | The commit |
| Pull request | Three CI jobs: lint and unit tests, warehouse tests and dbt on recorded data, Airflow DAG integrity | The merge (required checks) |
| Every dbt run | 127 data tests, including reconciliation between endpoints and calendar checks | The dependent models |
| Every dbt run | Source freshness (warn at 26 h, fail at 48 h) | Fails the `dbt_source_freshness` task, visible in Airflow |

Details: [ADR 0007](adr/0007-continuous-integration.md) and the data quality section of the
README.

## What is not here (yet)

- **Orchestration at scale**: LocalExecutor runs everything on one machine, which fits a daily
  batch of a few MB. Moving to Celery or Kubernetes only changes the Airflow deployment, not the
  DAGs ([ADR 0002](adr/0002-airflow-localexecutor-and-ingestion-schedule.md)).
- **Alerting**: failures are visible in Airflow, but nobody is notified.
- **Consumption layer**: the marts are queried with SQL; there is no dashboard yet.
