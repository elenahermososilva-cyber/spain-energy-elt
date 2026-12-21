# 0006. dbt in Airflow: Asset-triggered, Cosmos tasks, dbt in its own virtual environment

Status: accepted (milestone M6)

## Context

The marts must be rebuilt when new raw data has arrived, and only then. Data arrives from two
sources at different times (REE at 12:00, Open-Meteo at 12:30, and either can be late or
retried). Airflow needs to run dbt, whose dependencies are not compatible with the versions
Airflow pins.

## Decision

- **Assets instead of a clock.** Each ingestion task declares the raw table it writes as an
  *outlet* (`energy_pipeline/assets.py` builds the identifiers). `dbt_build` is scheduled on
  `AssetAll` of the four tables: it runs once every one of them has been updated since its last
  run. A clock ("dbt at 13:00") would run on stale data after a late or retried ingestion.
- **dbt in its own virtual environment** (`/opt/dbt_venv`) inside the Airflow image, with the
  versions exported from `uv.lock` (`make dbt-requirements`): the image runs the same dbt as a
  local `make dbt-build`. The dbt packages are installed when the image is built, so a task
  never needs the network. The project is mounted read-only; dbt writes to `/tmp`.
- **Cosmos** (`DbtTaskGroup`, tests after each model, subprocess invocation) renders the project
  as Airflow tasks: one per seed and model, each followed by its tests. The first version was a
  single `BashOperator` running `dbt build`; it worked, but a failure showed as one opaque task
  and a retry rebuilt everything.
- A final task runs `dbt source freshness`.
- One active run at a time: two builds on the same tables would fight over them.

## Alternatives considered

- **dbt in Airflow's own Python environment**: pins clash with Airflow's constraints.
- **Cosmos with `DBT_RUNNER`** (dbt imported inside Airflow's process): needs dbt in that
  environment, which is the point above.
- **Loading the project from a precompiled `manifest.json`** (faster DAG parsing): needs a
  build step before every deploy; `dbt ls` at parse time is enough at this size.
- **`ExternalTaskSensor` or a cron after the ingestion**: couples the DAGs by time and holds a
  worker slot while waiting.

## Consequences

- A **backfill emits Asset events too**. With the four-table condition dbt does not run while
  only one source is being backfilled, but after loading history the incremental marts only
  recompute the last days: run `make dbt-full-refresh`.
- Cosmos starts dbt with a reduced environment, so the DAG passes explicitly what dbt needs
  (`DBT_PACKAGES_INSTALL_PATH`, target and log paths), and turns partial parse off: the cache dbt
  leaves in the mounted project comes from another machine, with its own absolute paths.
- Cosmos runs dbt without `package-lock.yml`, and dbt then expects `packages.yml` to name every
  installed package: `dbt_date`, which `dbt_expectations` pulls in, is listed there as well.
- Changing a model needs no rebuild of the image (the project is mounted); changing a dbt
  package or version does.

## Found while building it

- A DAG run triggered **by hand has no `logical_date`** in Airflow 3, which the ingestion
  tasks used (they only ran from the schedule or a backfill until now). The run moment falls
  back to `run_after` (`moment_of_run`).
- Two ingestion runs over the same days (one scheduled, one manual) clashed on a shared
  temporary file name in the landing zone: 76 of 200 concurrent writes failed in a test. Each
  write now uses its own temporary name.
