"""Run dbt with the settings from ``.env`` (dbt only reads real environment variables).

Usage: ``uv run python scripts/run_dbt.py build --select staging``
The project and profile live in ``dbt/energy``; real environment variables win over ``.env``.
"""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DBT_DIR = ROOT / "dbt" / "energy"


def main(argv: list[str]) -> int:
    load_dotenv(ROOT / ".env")
    env = {"DBT_PROFILES_DIR": str(DBT_DIR), "DBT_PROJECT_DIR": str(DBT_DIR), **os.environ}
    return subprocess.run(["dbt", *argv], env=env, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
