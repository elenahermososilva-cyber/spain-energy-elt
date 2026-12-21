# CLAUDE.md

Guidance for AI coding assistants working in this repository.

## Project: spain-energy-elt
Daily batch ELT of Spanish electricity data (Red Eléctrica REData API: demand, generation by technology, prices) enriched with weather (Open-Meteo). Both APIs are free and need no key.

## Working agreement
- Code, comments, commit messages, docs and READMEs are in **English**.
- Explain the reasoning behind design decisions; record significant ones as ADRs in `docs/adr/`.
- The assistant never commits, pushes or merges: the maintainer reviews every change and commits it.
- Commits follow Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `ci:`).

### Stack
- Python 3.12, managed with uv; ruff; pytest; pre-commit
- Apache Airflow 3.x in Docker Compose (LocalExecutor), Assets for data-aware scheduling
- PostgreSQL as warehouse (separate container from Airflow metadata DB)
- dbt-core + dbt-postgres (dbt_utils, dbt-expectations); later Astronomer Cosmos
- GitHub Actions for CI

### Architecture
API → ingestion (Python in `src/energy_pipeline/`) → landing zone `data/raw/<source>/<dataset>/date=YYYY-MM-DD.json` → Postgres `raw` schema (JSONB + `_ingested_at`, `_source_date`) → dbt `staging` → `intermediate` → `marts`.

### Conventions
- DAGs only orchestrate; business logic lives in `src/` and is unit-tested without Airflow.
- Ingestion must be idempotent (re-running a date replaces it) and support backfill.
- No secrets in the repo: use `.env` (gitignored) and `.env.example`.
- dbt naming: `stg_<source>__<entity>`, `int_<entity>_<verb>`, `fct_*`, `dim_*`. Every model has a YAML with description and tests.
- Small branches and PRs per milestone.

### Milestones (update the status as we go)
- [x] M0 Skeleton (repo, tooling, README)
- [x] M1 Explore the API, document the data contract (`docs/data-contract.md`)
- [x] M2 Ingestion without Airflow + tests
- [x] M3 Docker Compose + Airflow ingest DAG + backfill
- [x] M4 dbt sources + staging + tests + freshness
- [x] M5 Weather source + intermediate + incremental marts + dbt docs
- [x] M6 dbt orchestrated from Airflow (Cosmos), triggered by Assets
- [x] M7 CI with GitHub Actions
- [ ] M8 Showcase: diagram, ADRs, screenshots, dbt docs on GitHub Pages

### Useful commands
Run `make help` for the full list. On Windows, GNU make runs recipes with cmd.exe, so Makefile recipes must stay shell-agnostic (only `uv run ...`).
- `make install` — create `.venv`, install dependencies, install git hooks
- `make lint` / `make format` — ruff check / auto-fix + format
- `make test` — unit tests; `make test-integration` / `make test-cov` — need the warehouse (Docker)
- `make env` — create/complete `.env` with generated secrets
- `make up` / `make down` / `make ps` / `make logs` — Airflow + warehouse (UI on port 8080)
- `make db-up` — only the Postgres warehouse (port 5433); also creates/updates the `raw` tables
- `make test-dags` — DAG integrity tests inside the Airflow image
- `make backfill [DAG=ingest_weather] FROM=YYYY-MM-DD TO=YYYY-MM-DD` — load history through Airflow
- `make dbt-build` / `dbt-test` / `dbt-freshness` / `dbt-deps` / `dbt-docs` / `dbt-docs-serve` / `dbt-full-refresh` / `dbt-requirements` — dbt (runs `scripts/run_dbt.py`, which loads `.env`)
- `make ingest DATASET=demand|prices|balance|weather START=YYYY-MM-DD [END=]` — run the ingestion
- `make pre-commit` — run all pre-commit hooks on every file
- `make check` — lint + tests (what CI runs)
