"""Create an Airflow backfill for a range of *data* days.

Usage: ``backfill.py FROM TO`` (YYYY-MM-DD, both included). Used by `make backfill`.
A run ingests the day ``PUBLICATION_LAG_DAYS`` before its date, so the run dates are
shifted accordingly.
"""

import subprocess
import sys
from datetime import date, timedelta

from energy_pipeline.scheduling import PUBLICATION_LAG_DAYS


def backfill_command(first_day: date, last_day: date) -> list[str]:
    if last_day < first_day:
        raise ValueError(f"TO ({last_day}) is before FROM ({first_day})")
    lag = timedelta(days=PUBLICATION_LAG_DAYS)
    return [
        "docker", "compose", "exec", "-T", "airflow-scheduler",
        "airflow", "backfill", "create",
        "--dag-id", "ingest_ree",
        "--from-date", f"{first_day + lag}T00:00:00",
        "--to-date", f"{last_day + lag}T23:59:59",
        "--max-active-runs", "3",
    ]  # fmt: skip


def main(argv: list[str]) -> int:
    first_day, last_day = (date.fromisoformat(value) for value in argv)
    return subprocess.run(backfill_command(first_day, last_day), check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
