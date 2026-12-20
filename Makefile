# Developer shortcuts. Run `make help` to list them.
# Recipes only call `uv run ...` so they work with both sh (Linux/macOS/CI)
# and cmd.exe (Windows with GNU make).

.DEFAULT_GOAL := help
.PHONY: help install lint format test test-cov pre-commit check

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

test: ## Run the test suite
	uv run pytest

test-cov: ## Run the tests with a coverage report
	uv run pytest --cov --cov-report=term-missing

pre-commit: ## Run every pre-commit hook on all files
	uv run pre-commit run --all-files

check: lint test ## Lint + tests (what CI will run)
