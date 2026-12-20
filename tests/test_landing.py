"""Landing zone layout and overwrite behaviour (``tmp_path`` is a throwaway folder)."""

from datetime import date

from energy_pipeline.datasets import REE_DATASETS
from energy_pipeline.landing import write_raw


def test_writes_a_date_partitioned_file_and_overwrites_it(tmp_path) -> None:
    demand = REE_DATASETS["demand"]

    write_raw(tmp_path, demand, date(2024, 1, 15), b'{"version": 1}')
    path = write_raw(tmp_path, demand, date(2024, 1, 15), b'{"version": 2}')

    assert path == tmp_path / "ree" / "demand" / "date=2024-01-15.json"
    assert path.read_bytes() == b'{"version": 2}'
    assert list(path.parent.iterdir()) == [path]  # no temporary file left behind
