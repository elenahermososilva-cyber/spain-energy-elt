# Developer shortcuts. Run `make help` to list them.
# Recipes only call `uv run ...` so they work with both sh (Linux/macOS/CI)
# and cmd.exe (Windows with GNU make).

.DEFAULT_GOAL := help
.PHONY: help install env lint format test test-integration test-cov test-dags \
	db-up up down ps logs backfill ingest dbt-deps dbt-build dbt-test dbt-freshness dbt-full-refresh dbt-docs dbt-docs-serve dbt-requirements \
	pre-commit check

help: ## Show this help
	@uv run python scripts/make_help.py Makefile

install: ## Create the virtualenv, install dependencies and the git hooks
	uv sync
	uv run pre-commit install

lint: ## Lint and check formatting (no changes)
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format the code (`make lint` reports what is left)
	uv run ruff check --fix --exit-zero .
	uv run ruff format .

test: ## Run the unit tests (no network, no database)
	uv run pytest -m "not integration"

test-integration: db-up ## Run the tests that need the warehouse
	uv run pytest -m integration

test-cov: db-up ## Run all tests with a coverage report
	uv run pytest --cov --cov-report=term-missing

env: ## Create or complete .env, generating local secrets
	uv run python scripts/init_env.py

db-up: env ## Start only the Postgres warehouse and create the raw schema
	docker compose up -d --wait warehouse
	uv run energy-pipeline init-db

up: db-up ## Build and start Airflow and the warehouse (UI: http://localhost:8080)
	docker compose build airflow-init
	docker compose up -d --wait airflow-apiserver airflow-scheduler airflow-dag-processor airflow-triggerer

down: ## Stop the containers (data is kept in Docker volumes)
	docker compose down

ps: ## Show the state of the containers
	docker compose ps

logs: ## Follow the Airflow logs
	docker compose logs -f airflow-scheduler airflow-dag-processor airflow-apiserver

test-dags: env ## Check that the DAGs import and follow the rules (inside Docker)
	docker compose run --rm --build dag-tests

# Usage: make backfill [DAG=ingest_weather] FROM=2025-01-01 TO=2025-01-31 (data days, both included)
DAG ?= ingest_ree

backfill: ## Load history through Airflow: [DAG=ingest_ree|ingest_weather] FROM= TO=
	$(if $(and $(FROM),$(TO)),,$(error Usage: make backfill [DAG=ingest_weather] FROM=YYYY-MM-DD TO=YYYY-MM-DD))
	uv run python scripts/backfill.py $(DAG) $(FROM) $(TO)

# Usage: make ingest DATASET=prices START=2024-01-01 END=2024-01-07
DATASET ?= demand
END ?= $(START)

ingest: db-up ## Ingest a dataset: DATASET=demand|prices|balance|weather START= [END=]
	$(if $(START),,$(error Usage: make ingest DATASET=demand START=YYYY-MM-DD [END=YYYY-MM-DD]))
	uv run energy-pipeline ingest $(if $(filter weather,$(DATASET)),weather,ree $(DATASET)) --start $(START) --end $(END)

dbt-deps: ## Install the dbt packages (dbt_utils, dbt_expectations)
	uv run python scripts/run_dbt.py deps

dbt-build: db-up dbt-deps ## Run the dbt models and their tests
	uv run python scripts/run_dbt.py build

dbt-full-refresh: db-up dbt-deps ## Rebuild the incremental marts from scratch (after loading history)
	uv run python scripts/run_dbt.py build --full-refresh

dbt-test: db-up dbt-deps ## Run only the dbt tests
	uv run python scripts/run_dbt.py test

dbt-freshness: db-up dbt-deps ## Check that the raw tables are recent
	uv run python scripts/run_dbt.py source freshness

dbt-requirements: ## Regenerate airflow/dbt-requirements.txt (the dbt versions inside the Airflow image) from uv.lock
	uv export --only-group dbt --no-hashes --no-emit-project -o airflow/dbt-requirements.txt

dbt-docs: dbt-deps ## Generate the dbt documentation (docs and lineage graph)
	uv run python scripts/run_dbt.py docs generate

dbt-docs-serve: dbt-docs ## Serve the dbt documentation at http://localhost:8081
	uv run python scripts/run_dbt.py docs serve --port 8081

pre-commit: ## Run every pre-commit hook on all files
	uv run pre-commit run --all-files

check: lint test ## Lint + tests (what CI will run)
