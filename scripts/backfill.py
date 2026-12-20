"""Create an Airflow backfill for a range of *data* days.

Usage: ``backfill.py DAG_ID FROM TO`` (YYYY-MM-DD, both included). Used by `make backfill`.
A run ingests the day ``PUBLICATION_LAG_DAYS`` before its date, so the run dates are
shifted accordingly.
"""

import subprocess
import sys
from dataclasses import dataclass
from datetime import date, timedelta

from energy_pipeline.scheduling import PUBLICATION_LAG_DAYS


@dataclass(frozen=True)
class BackfillSettings:
    days_before: int  # extra earlier days the first local day needs
    max_active_runs: int


DAGS = {
    "ingest_ree": BackfillSettings(days_before=0, max_active_runs=3),
    # Weather is partitioned by UTC day, but the first local (Madrid) day also needs the
    # last hours of the previous UTC day. The API limits are strict: one run at a time.
    "ingest_weather": BackfillSettings(days_before=1, max_active_runs=1),
}


def backfill_command(dag_id: str, first_day: date, last_day: date) -> list[str]:
    if last_day < first_day:
        raise ValueError(f"TO ({last_day}) is before FROM ({first_day})")
    settings = DAGS[dag_id]
    lag = timedelta(days=PUBLICATION_LAG_DAYS)
    first_run = first_day - timedelta(days=settings.days_before) + lag
    return [
        "docker", "compose", "exec", "-T", "airflow-scheduler",
        "airflow", "backfill", "create",
        "--dag-id", dag_id,
        "--from-date", f"{first_run}T00:00:00",
        "--to-date", f"{last_day + lag}T23:59:59",
        "--max-active-runs", str(settings.max_active_runs),
    ]  # fmt: skip


def main(argv: list[str]) -> int:
    dag_id, first, last = argv
    command = backfill_command(dag_id, date.fromisoformat(first), date.fromisoformat(last))
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
