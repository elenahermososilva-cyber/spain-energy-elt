"""Landing zone: the untouched API responses, one file per dataset and day.

``<root>/<source>/<dataset>/date=YYYY-MM-DD.json`` (Hive-style partitioning, as in a
data lake). Re-ingesting a day overwrites its file.
"""

from datetime import date
from pathlib import Path
from uuid import uuid4

from energy_pipeline.datasets import Dataset


def landing_path(root: Path, dataset: Dataset, day: date) -> Path:
    return root / dataset.source / dataset.name / f"date={day.isoformat()}.json"


def write_raw(root: Path, dataset: Dataset, day: date, content: bytes) -> Path:
    path = landing_path(root, dataset, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write to a temporary file and rename: a crash never leaves a half-written file. The name
    # is unique, so two runs writing the same day at the same time (a scheduled and a manual
    # one) do not rename each other's file.
    temporary = path.with_suffix(f".json.{uuid4().hex}.tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
    return path
