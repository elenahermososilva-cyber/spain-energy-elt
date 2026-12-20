# CLAUDE.md

## Who I am and why this repo exists
- I'm Elena, a student of the AI & Big Data specialization (background: DAM). Goal: a junior data engineer role (Accenture first, then remote for international companies).
- This repo is project 1 of a 2–3 project GitHub portfolio. Recruiters and interviewers will read it, so clarity and good practices matter more than size.
- Portfolio plan: (1) this batch ELT with Airflow + dbt; (2) Azure Databricks medallion lakehouse with Terraform + CI; (3) evolve my seismic observatory to Event Hubs + Spark Structured Streaming.

## How to work with me — IMPORTANT
- Claude writes all the code, config and commands; I don't write code or do manual steps. I guide the decisions.
- Explain step by step what you are doing and why (concepts, trade-offs, links to official docs), so I fully understand everything that gets built.
- **Never run `git commit` (or push/merge). I make all commits myself.** Suggest commit messages (Conventional Commits) when a step is done.
- Always talk to me in **Spanish**. Code, comments, commit messages, docs and READMEs are in **English**.
- Personal notes in Spanish (scope, step-by-step plan) live in `notes/` (gitignored): `notes/plan-proyecto-1.md`.

## Project: spain-energy-elt
Daily batch ELT of Spanish electricity data (Red Eléctrica REData API: demand, generation by technology, prices) enriched with weather (Open-Meteo). Both APIs are free and need no key.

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
- Small branches and PRs per milestone; Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).

### Milestones (update the status as we go)
- [x] M0 Skeleton (repo, tooling, README)
- [ ] M1 Explore the API, document the data contract
- [ ] M2 Ingestion without Airflow + tests
- [ ] M3 Docker Compose + Airflow ingest DAG + backfill
- [ ] M4 dbt sources + staging + tests + freshness
- [ ] M5 Weather source + intermediate + incremental marts + dbt docs
- [ ] M6 dbt orchestrated from Airflow (Bash → Cosmos), triggered by Assets
- [ ] M7 CI with GitHub Actions
- [ ] M8 Showcase: diagram, ADRs, screenshots, dbt docs on GitHub Pages

### Useful commands
Run `make help` for the full list. On Windows, GNU make runs recipes with cmd.exe, so Makefile recipes must stay shell-agnostic (only `uv run ...`).
- `make install` — create `.venv`, install dependencies, install git hooks
- `make lint` / `make format` — ruff check / auto-fix + format
- `make test` / `make test-cov` — pytest (with coverage)
- `make pre-commit` — run all pre-commit hooks on every file
- `make check` — lint + tests (what CI runs)
