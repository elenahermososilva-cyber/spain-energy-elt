"""Load the recorded API responses of ``tests/fixtures`` into the ``raw`` schema.

Used by CI to give dbt a small but real dataset in an empty warehouse: it contains a normal
day, a 25-hour day (clock change) and quarter-hourly prices. Never run it against a warehouse
with real data you care about: it replaces the rows of those days.
"""

import sys
from datetime import date
from pathlib import Path

from energy_pipeline.clients.base import ApiResponse
from energy_pipeline.config import WarehouseSettings
from energy_pipeline.datasets import OPEN_METEO_WEATHER, REE_DATASETS, Dataset
from energy_pipeline.loaders import connect, init_schema, load_raw
from energy_pipeline.locations import LOCATIONS

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

# (dataset, day the data belongs to, file). REE days are local days, weather days are UTC days.
FIXTURES: tuple[tuple[Dataset, date, str], ...] = (
    (REE_DATASETS["demand"], date(2024, 1, 15), "ree_demand_2024-01-15.json"),
    (REE_DATASETS["demand"], date(2024, 10, 27), "ree_demand_2024-10-27_dst.json"),
    (REE_DATASETS["prices"], date(2024, 1, 15), "ree_prices_2024-01-15.json"),
    (REE_DATASETS["prices"], date(2025, 10, 26), "ree_prices_2025-10-26_dst_quarter_hourly.json"),
    (REE_DATASETS["balance"], date(2024, 1, 15), "ree_balance_2024-01-15.json"),
    (REE_DATASETS["balance"], date(2024, 10, 27), "ree_balance_2024-10-27.json"),
    (OPEN_METEO_WEATHER, date(2024, 1, 15), "open_meteo_2024-01-15.json"),
)


def main() -> int:
    with connect(WarehouseSettings()) as conn:
        init_schema(conn)
        for dataset, day, filename in FIXTURES:
            metadata = {}
            if dataset == OPEN_METEO_WEATHER:
                metadata = {"_locations": [location.key for location in LOCATIONS]}
            response = ApiResponse(
                url=f"fixture://{filename}",
                content=(FIXTURES_DIR / filename).read_bytes(),
                metadata=metadata,
            )
            load_raw(conn, dataset, day, response)
            print(f"loaded {dataset.raw_table} {day} from {filename}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
