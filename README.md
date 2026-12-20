# spain-energy-elt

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

## Tech stack

| Area | Tools |
|---|---|
| Language & tooling | Python 3.12, uv, ruff, pytest, pre-commit |
| Orchestration | Apache Airflow 3 (Docker Compose, LocalExecutor) |
| Warehouse | PostgreSQL |
| Transformation | dbt-core, dbt-postgres, dbt_utils, dbt-expectations |
| CI | GitHub Actions |

## Getting started

Requirements: [uv](https://docs.astral.sh/uv/), GNU Make and Docker (from milestone 3).

```bash
git clone https://github.com/elenahermososilva-cyber/spain-energy-elt.git
cd spain-energy-elt
cp .env.example .env
make install   # virtualenv + dependencies + git hooks
make check     # lint + tests
make help      # list every available command
```

## Repository layout

```
├── airflow/dags/          # Airflow DAGs (orchestration only)
├── dbt/                   # dbt project (staging → intermediate → marts)
├── docs/adr/              # Architecture Decision Records
├── scripts/               # Developer helper scripts
├── src/energy_pipeline/   # Ingestion logic, unit-tested without Airflow
├── tests/                 # pytest suite
├── data/                  # Local landing zone (gitignored)
├── Makefile               # Developer shortcuts
└── pyproject.toml         # Project metadata, dependencies and tool config
```

## Roadmap

- [x] M0 — Project skeleton and tooling
- [ ] M1 — API exploration and data contract
- [ ] M2 — Ingestion (no Airflow) with tests
- [ ] M3 — Docker Compose + Airflow ingestion DAG + backfill
- [ ] M4 — dbt sources, staging models, tests and freshness
- [ ] M5 — Weather source, intermediate and incremental marts, dbt docs
- [ ] M6 — dbt orchestrated from Airflow (Bash → Cosmos), triggered by Assets
- [ ] M7 — CI with GitHub Actions
- [ ] M8 — Showcase: diagrams, ADRs, screenshots, dbt docs on GitHub Pages
