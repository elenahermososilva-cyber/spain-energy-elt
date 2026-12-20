# Developer shortcuts. Run `make help` to list them.
# Recipes only call `uv run ...` so they work with both sh (Linux/macOS/CI)
# and cmd.exe (Windows with GNU make).

.DEFAULT_GOAL := help
.PHONY: help install lint format test test-integration test-cov db-up db-down ingest pre-commit check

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

db-up: ## Start the Postgres warehouse (needs Docker and .env)
	docker compose up -d --wait warehouse

db-down: ## Stop the containers (data is kept in the Docker volume)
	docker compose down

# Usage: make ingest DATASET=prices START=2024-01-01 END=2024-01-07
DATASET ?= demand
END ?= $(START)

ingest: db-up ## Ingest a REE dataset: DATASET=demand|prices|balance START= [END=]
	uv run energy-pipeline ingest ree $(DATASET) --start $(START) --end $(END)

pre-commit: ## Run every pre-commit hook on all files
	uv run pre-commit run --all-files

check: lint test ## Lint + tests (what CI will run)
