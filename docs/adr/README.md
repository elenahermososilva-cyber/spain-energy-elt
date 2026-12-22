# Architecture Decision Records

Each record explains one significant decision: the context, what was decided, which
alternatives were rejected and what it costs. They are short on purpose and are never rewritten
after the fact; a decision that changes gets a new record.

| # | Decision | In one line |
|---|---|---|
| [0001](0001-idempotent-raw-ingestion.md) | Idempotent ingestion | One landing file and one raw row per dataset and day; loads are upserts, so retries and backfills are safe. |
| [0002](0002-airflow-localexecutor-and-ingestion-schedule.md) | Airflow executor and schedule | LocalExecutor is enough for one machine; each run loads the day published two days earlier and re-reads the last week to pick up REE revisions. |
| [0003](0003-timestamps-as-instants.md) | Timestamps as instants | Store exact instants (`timestamptz`) and derive the Madrid calendar day, so 23- and 25-hour days need no special case. |
| [0004](0004-weather-ingestion.md) | Weather ingestion | One request per day for all 8 cities, with the city order kept next to the response. |
| [0005](0005-marts-grain-and-incremental-strategy.md) | Marts | Hourly grain with a daily rollup, built incrementally with `delete+insert` over a rolling window. |
| [0006](0006-dbt-in-airflow-with-assets-and-cosmos.md) | dbt in Airflow | dbt starts when all four raw tables are fresh (Assets), runs as one Airflow task per model (Cosmos) and lives in its own virtual environment. |
| [0007](0007-continuous-integration.md) | Continuous integration | Three independent jobs; the warehouse is built from recorded API responses, so CI never calls a real API. |
| [0008](0008-dbt-docs-on-github-pages.md) | dbt docs on GitHub Pages | The documentation site is rebuilt from `main` and published by a workflow, never committed. |

New records are numbered in order and use the same sections: *Context*, *Decision*,
*Alternatives considered*, *Consequences*.
