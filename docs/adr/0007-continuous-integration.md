# 0007. Continuous integration: three independent jobs and a warehouse built from fixtures

Status: accepted (milestone M7)

## Context

`main` is protected: every change arrives through a pull request. Until now the only guard was
the pre-commit hooks on the author's machine and a review. The project has three kinds of
checks that need different things: fast Python checks, tests that need Postgres, and DAG
checks that need the Airflow image.

## Decision

One workflow (`.github/workflows/ci.yml`) with **three jobs that run in parallel**:

- **Lint and unit tests**: the same pre-commit hooks as `git commit` (so CI and laptop cannot
  disagree) and the unit tests with coverage.
- **Warehouse tests and dbt**: a Postgres service starts empty; the job creates the `raw`
  schema with `energy-pipeline init-db`, runs the integration tests, loads the **recorded API
  responses** (`tests/fixtures`, via `scripts/load_fixtures.py`) and runs `dbt build` and
  `dbt source freshness`. This proves the schema can be created from nothing and that the
  models and their tests work on real data, including a 25-hour day and quarter-hourly prices.
- **Airflow DAGs**: `make test-dags`, which builds the production Airflow image (with Cosmos
  and dbt) and imports every DAG. A broken image or DAG file fails the pull request.

Other choices:

- `UV_LOCKED=1`: CI fails if `uv.lock` does not match `pyproject.toml`, instead of silently
  resolving other versions.
- Workflow permissions are read-only, and no job needs a secret: the APIs are public and the
  database is a throwaway service. CI never calls the real APIs, so it does not depend on
  them being up or on their rate limits.
- A new push to a branch cancels the run still going for it.
- Dependabot opens weekly pull requests for the actions, the Python packages and the Docker
  base image; each one is checked by this same CI.
- The jobs are required to merge through the `protect-main` ruleset (names: "Lint and unit
  tests", "Warehouse tests and dbt", "Airflow DAGs").

## Alternatives considered

- **Call the real APIs in CI**: more realistic, but flaky (outages, rate limits) and slow.
- **Run the whole Docker Compose stack in CI**: it would test more, but takes minutes and
  fails for reasons unrelated to the change. The pieces are tested separately instead.
- **One job with sequential steps**: simpler, but a lint error would hide whether the dbt
  models work, and total time is the sum instead of the longest job.
- **Pin each action to a commit hash**: the safest against a compromised tag; major-version
  tags plus Dependabot were chosen for readability, and it can be tightened later.

## Consequences

- The dbt job exercises a tiny dataset (7 raw rows). It checks that models run and tests pass,
  not data volume or performance.
- The reconciliation test between demand and balance needs both datasets for every day, so a
  fixture day without its counterpart fails the build: the balance of 2024-01-15 was added for
  that reason.
- The job and its setup must be kept in line with the local commands (the loader script is
  the only CI-only piece).

## Addendum (after M8): the generated requirements file

`airflow/dbt-requirements.txt` is generated from `uv.lock` (`make dbt-requirements`) and tells
the Airflow image which dbt versions to install. Dependabot's first five pull requests edited
that file line by line (python-dateutil, pathspec, mashumaro, more-itertools, agate); all five
failed in the *Airflow DAGs* job with `ResolutionImpossible`, because the new versions conflict
with the limits dbt declares. The job did its work, but the cause was a bot editing a file that
is not a source of truth. Two changes:

- `dependabot.yml` excludes the file, so dependencies are bumped in `pyproject.toml` and
  `uv.lock` only.
- The *Lint and unit tests* job regenerates the file and fails if it differs from the committed
  one, with a message that says what to run. This also catches a forgotten
  `make dbt-requirements` after a manual upgrade.
