# spain-energy-elt

[![CI](https://github.com/elenahermososilva-cyber/spain-energy-elt/actions/workflows/ci.yml/badge.svg)](https://github.com/elenahermososilva-cyber/spain-energy-elt/actions/workflows/ci.yml)

> **Status: work in progress** — built milestone by milestone (see [Roadmap](#roadmap)).

Daily batch **ELT pipeline** for Spanish electricity data from Red Eléctrica
([REData API](https://www.ree.es/es/datos/apidatos)): demand, generation by technology and
prices, enriched with weather data from [Open-Meteo](https://open-meteo.com/).
Orchestrated with **Apache Airflow**, modelled with **dbt** on a **PostgreSQL** warehouse.

## Business question

> How much does renewable generation weigh in the Spanish electricity mix, and how does it
> relate to electricity prices and to demand depending on the weather?

## Architecture

```mermaid
flowchart LR
    REE[REE REData API] --> ING
    OM[Open-Meteo API] --> ING
    subgraph Airflow
        ING[Ingestion<br/>Python package] --> DBT[dbt build]
    end
    ING --> LZ[(Landing zone<br/>raw JSON by date)]
    ING --> RAW[(Postgres<br/>raw schema · JSONB)]
    DBT --> STG[staging] --> INT[intermediate] --> MART[marts<br/>facts & dimensions]
    RAW --> STG
```

- **Extract & Load**: a Python package (`src/energy_pipeline`) calls the APIs with retries,
  stores the untouched responses in a date-partitioned landing zone
  (`data/raw/<source>/<dataset>/date=YYYY-MM-DD.json`) and loads them into Postgres as JSONB.
  Loads are **idempotent**: re-running a date replaces it, which makes retries and backfills safe.
- **Transform**: dbt flattens and types the raw JSON (`staging`), joins sources
  (`intermediate`) and builds analytics-ready facts and dimensions (`marts`), with tests and
  documentation.
- **Orchestrate**: Airflow runs the daily ingestion and triggers dbt through data-aware
  scheduling (Assets).

## Data sources

| Dataset | Source | Grain |
|---|---|---|
| Electricity demand | REE `demanda/evolucion` (peninsular system) | Hourly |
| Electricity prices (PVPC and spot market) | REE `mercados/precios-mercados-tiempo-real` | Hourly; spot in 15-min periods since 2025 |
| Electricity balance (generation by technology, renewable share, storage, exchanges) | REE `balance/balance-electrico` (peninsular system) | Daily |
| Weather in 8 peninsular cities | Open-Meteo Historical Weather API | Hourly (UTC) |

Fields, units, time zones, latency, revisions and API quirks (DST days, quarter-hourly prices,
"no data" returned as HTTP 502…) are documented in the **[data contract](docs/data-contract.md)**.

## Tech stack

| Area | Tools |
|---|---|
| Language & tooling | Python 3.12, uv, ruff, pytest, pre-commit |
| Orchestration | Apache Airflow 3 (Docker Compose, LocalExecutor) |
| Warehouse | PostgreSQL |
| Transformation | dbt-core, dbt-postgres, dbt_utils, dbt-expectations |
| CI | GitHub Actions |

## Getting started

Requirements: [uv](https://docs.astral.sh/uv/), GNU Make and Docker.

```bash
git clone https://github.com/elenahermososilva-cyber/spain-energy-elt.git
cd spain-energy-elt
make install   # virtualenv + dependencies + git hooks
make env       # creates .env with random local secrets
make check     # lint + tests
make help      # list every available command
```

### Run the pipeline with Airflow

```bash
make up        # builds the image and starts Airflow + warehouse (needs ~4 GB for Docker)
# UI: http://localhost:8080 (user and password: AIRFLOW_ADMIN_* in .env)
# Switch on the `ingest_ree`, `ingest_weather` and `dbt_build` DAGs
# (ingestion runs daily at 12:00 and 12:30 Europe/Madrid; dbt follows by itself)
make backfill FROM=2025-01-01 TO=2025-01-31                      # REE history
make backfill DAG=ingest_weather FROM=2025-01-01 TO=2025-01-31   # weather history
make dbt-full-refresh                                            # rebuild the marts after loading history
make down      # stop (data is kept)
```

Each daily run ingests the day published two days earlier and re-reads the previous week to
pick up revisions ([ADR 0002](docs/adr/0002-airflow-localexecutor-and-ingestion-schedule.md)).
The weather API has strict usage limits, so its history is loaded one day at a time
([ADR 0004](docs/adr/0004-weather-ingestion.md)).

dbt is not on a clock: every ingestion task declares the raw table it updates as an Airflow
*Asset*, and `dbt_build` is scheduled on all four of them, so it starts once REE and Open-Meteo
have both delivered. [Cosmos](https://astronomer.github.io/astronomer-cosmos/) renders the dbt
project as one Airflow task per seed and model, each followed by its tests
([ADR 0006](docs/adr/0006-dbt-in-airflow-with-assets-and-cosmos.md)).

### Run the ingestion without Airflow

```bash
# Starts the Postgres warehouse and creates the raw tables if needed, then ingests
make ingest DATASET=demand START=2024-01-01 END=2024-01-07
make ingest DATASET=prices START=2024-01-01
make ingest DATASET=balance START=2024-01-01
make ingest DATASET=weather START=2024-01-01 END=2024-01-07
```

Re-running any command replaces those days instead of duplicating them
([ADR 0001](docs/adr/0001-idempotent-raw-ingestion.md)).

## Data transformation and quality

dbt flattens the raw JSON into typed `staging` views (`stg_ree__demand`, `stg_ree__prices`,
`stg_ree__balance`, `stg_open_meteo__weather_hourly`). `intermediate` models aggregate the
prices to hours, average the 8 cities into one population-weighted weather series and join
everything by hour. `marts` expose `fct_energy_hourly` and `fct_energy_daily` (incremental),
`fct_generation_daily`, `dim_date` and `dim_technology`
([ADR 0005](docs/adr/0005-marts-grain-and-incremental-strategy.md)). All timestamps are exact instants (`timestamptz`), so the 23- and 25-hour
days of the clock changes are handled correctly ([ADR 0003](docs/adr/0003-timestamps-as-instants.md)).

```bash
make dbt-build       # models + tests
make dbt-freshness   # is the raw data recent?
make dbt-docs-serve  # documentation and lineage graph at http://localhost:8081
```

What is checked (over 120 tests):

- **Keys and types**: unique grain, not null, accepted values, plausible ranges
  (prices between -500 and 5,000 EUR/MWh, demand > 0).
- **Calendar**: every day has exactly the hours the Europe/Madrid calendar says (23, 24 or 25),
  computed by the database from the time zone rules.
- **Reconciliation between endpoints**: the sum of the hourly demand equals the daily balance,
  and renewable + non-renewable generation equals the total.
- **Weather**: plausible ranges per variable, one row per city and hour, every city key known,
  and all 8 cities present in every hour.
- **Marts**: unique grain, every day and technology exists in its dimension, and each day has
  exactly as many hours of demand as the calendar says.
- **Freshness**: `raw` tables are warned after 26 h and fail after 48 h without new data.

## Continuous integration

Every pull request and every push to `main` runs three independent jobs
([ADR 0007](docs/adr/0007-continuous-integration.md)):

| Job | What it checks |
|---|---|
| Lint and unit tests | The pre-commit hooks (whitespace, line endings, YAML/TOML, ruff, `uv.lock` in sync) and the unit tests with coverage |
| Warehouse tests and dbt | On an empty Postgres: creates the `raw` schema, runs the loader tests, loads recorded API responses (a normal day, a 25-hour day, quarter-hourly prices) and runs `dbt build` and the freshness check |
| Airflow DAGs | Builds the Airflow image (with dbt and Cosmos) and checks that every DAG imports and follows the rules |

Nothing needs a secret, and the same commands run locally (`make check`, `make test-integration`,
`make test-dags`). Dependabot proposes weekly updates of the actions, the Python packages and the
Airflow image.

## Repository layout

```
├── .github/               # CI workflow and Dependabot
├── airflow/               # Docker image and DAGs (orchestration only)
├── dbt/energy/            # dbt project (staging → intermediate → marts)
├── docs/                  # Data contract and Architecture Decision Records (adr/)
├── scripts/               # API exploration, fixture download and developer helpers
├── src/energy_pipeline/   # Ingestion logic, unit-tested without Airflow
├── tests/                 # pytest suite (fixtures/ holds real API responses)
├── data/                  # Local landing zone (gitignored)
├── Makefile               # Developer shortcuts
└── pyproject.toml         # Project metadata, dependencies and tool config
```

## Roadmap

- [x] M0 — Project skeleton and tooling
- [x] M1 — API exploration and data contract
- [x] M2 — Ingestion (no Airflow) with tests
- [x] M3 — Docker Compose + Airflow ingestion DAG + backfill
- [x] M4 — dbt sources, staging models, tests and freshness
- [x] M5 — Weather source, intermediate and incremental marts, dbt docs
- [x] M6 — dbt orchestrated from Airflow (Cosmos), triggered by Assets
- [x] M7 — CI with GitHub Actions
- [ ] M8 — Showcase: diagrams, ADRs, screenshots, dbt docs on GitHub Pages
