"""Landing zone layout and overwrite behaviour (``tmp_path`` is a throwaway folder)."""

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.landing import write_raw


def test_writes_a_date_partitioned_file_and_overwrites_it(tmp_path) -> None:
    demand = REE_DATASETS["demand"]

    write_raw(tmp_path, demand, date(2024, 1, 15), b'{"version": 1}')
    path = write_raw(tmp_path, demand, date(2024, 1, 15), b'{"version": 2}')

    assert path == tmp_path / "ree" / "demand" / "date=2024-01-15.json"
    assert path.read_bytes() == b'{"version": 2}'
    assert list(path.parent.iterdir()) == [path]  # no temporary file left behind


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows refuses to rename onto a file that is being renamed; Airflow runs on Linux",
)
def test_two_runs_writing_the_same_day_at_once_do_not_clash(tmp_path) -> None:
    demand = REE_DATASETS["demand"]

    def write(version: int) -> None:
        write_raw(tmp_path, demand, date(2024, 1, 15), b'{"version": %d}' % version)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(200)))  # raises if any write fails

    assert len(list((tmp_path / "ree" / "demand").iterdir())) == 1
