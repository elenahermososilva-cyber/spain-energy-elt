# 0002. Airflow with LocalExecutor, and which days each run ingests

Status: accepted (milestone M3)

## Context

The pipeline runs on one machine. REE publishes demand and balance two days later and revises
past data (see the [data contract](../data-contract.md)).

## Decision

- **LocalExecutor**: tasks run as subprocesses of the scheduler. The compose file is derived
  from the official one without Celery, Redis, workers and Flower.
- **Two databases**: Airflow metadata and the warehouse live in separate Postgres containers.
- **Schedule**: every day at 12:00 Europe/Madrid (`CronTriggerTimetable`). A run on day D
  ingests **D-2** and re-ingests the **7 previous days**.
- **Failure rule**: if D-2 has no data the task fails and is retried; gaps in the look-back
  window are only logged.
- **History**: loaded with Airflow backfills (`make backfill`), where each run ingests only
  its own day. `catchup` is disabled.
- **Configuration**: the package reads the same `WAREHOUSE_*` variables in the CLI, the tests
  and Airflow, instead of an Airflow Connection that only Airflow could use.

## Alternatives considered

- **CeleryExecutor / KubernetesExecutor**: needed to spread tasks over several machines.
- **`catchup=True`**: creates the history as soon as the DAG is switched on, with less control.

## Consequences

- Six containers on a laptop; no horizontal scaling.
- Revisions older than 9 days are only picked up by running a backfill again with
  `--reprocess-behavior completed`.
- Changing Airflow's version means updating `airflow/Dockerfile`, `docker-compose.yml` and the
  pinned versions in `pyproject.toml` together.
