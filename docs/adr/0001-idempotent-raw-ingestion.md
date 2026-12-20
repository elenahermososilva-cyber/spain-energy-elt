# 0001. Idempotent ingestion: one landing file and one raw row per day

Status: accepted (milestone M2)

## Context

The ingestion will be retried after failures, re-run to pick up REE revisions and used to
backfill years of history. Running it twice for the same day must not duplicate data.

## Decision

- The unit of ingestion is **one dataset and one day**, one API request each.
- The response body is stored untouched in `data/raw/<source>/<dataset>/date=YYYY-MM-DD.json`
  and as `jsonb` in `raw.<source>_<dataset>`, keyed by `_source_date`.
- Loads are an upsert (`INSERT ... ON CONFLICT (_source_date) DO UPDATE`), one transaction
  per day.
- A day without data is skipped: it never erases what was stored before.

## Alternatives considered

- **Append every response and deduplicate in dbt**: keeps the revision history, but the raw
  tables grow with every re-run and every model has to deduplicate.
- **`DELETE` + `INSERT`**: equivalent result; the upsert does it in a single atomic statement.
- **One request per month** (the API allows 31 days): fewer requests, but the response would
  have to be split by day before storing it, so raw would no longer be what the API sent.

## Consequences

- Retries, re-runs and backfills are safe.
- Previous versions of a day are not kept (REE revisions overwrite them).
- A two-year backfill makes about 2,200 requests; with a short pause between them this is
  slow but acceptable for a one-off.
