# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx"]
# ///
"""Download real API responses into ``tests/fixtures/`` (milestone M1).

The fixtures are used by the unit tests (mocked HTTP) and by CI. Dates are fixed
and chosen to cover the edge cases described in ``docs/data-contract.md``.
Re-run only when the contract changes:

    uv run scripts/download_fixtures.py
"""

import json
import time
from pathlib import Path
from typing import Any

import httpx

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

REE_BASE = "https://apidatos.ree.es/en/datos"
PENINSULAR = {"geo_trunc": "electric_system", "geo_limit": "peninsular", "geo_ids": "8741"}

OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_HOURLY = [
    "temperature_2m",
    "relative_humidity_2m",
    "cloud_cover",
    "wind_speed_100m",
    "shortwave_radiation",
    "precipitation",
]
# Peninsular capitals spread across climate zones (weights are defined in M5).
CITIES = {
    "madrid": (40.4168, -3.7038),
    "barcelona": (41.3874, 2.1686),
    "valencia": (39.4699, -0.3763),
    "sevilla": (37.3891, -5.9845),
    "zaragoza": (41.6488, -0.8891),
    "malaga": (36.7213, -4.4214),
    "bilbao": (43.2630, -2.9350),
    "a_coruna": (43.3623, -8.4115),
}


def ree_request(
    widget: str, start: str, end: str, trunc: str, geo: dict[str, str]
) -> httpx.Response:
    params = {"start_date": start, "end_date": end, "time_trunc": trunc, **geo}
    return httpx.get(f"{REE_BASE}/{widget}", params=params, timeout=120)


def ree_day(widget: str, day: str, trunc: str, geo: dict[str, str]) -> httpx.Response:
    return ree_request(widget, f"{day}T00:00", f"{day}T23:59", trunc, geo)


def open_meteo_day(day: str, hourly: str) -> httpx.Response:
    params = {
        "latitude": ",".join(str(lat) for lat, _ in CITIES.values()),
        "longitude": ",".join(str(lon) for _, lon in CITIES.values()),
        "start_date": day,
        "end_date": day,
        "hourly": hourly,
        "timezone": "GMT",
    }
    return httpx.get(OPEN_METEO_ARCHIVE, params=params, timeout=120)


def save(name: str, response: httpx.Response, expected_status: int) -> None:
    if response.status_code != expected_status:
        raise RuntimeError(f"{name}: expected HTTP {expected_status}, got {response.status_code}")
    body: Any = response.json()
    path = FIXTURES_DIR / name
    # newline="\n": keep LF on Windows too (text mode would write CRLF)
    content = json.dumps(body, indent=2, ensure_ascii=False) + "\n"
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"saved {path.relative_to(FIXTURES_DIR.parent.parent)} ({path.stat().st_size:,} bytes)")
    time.sleep(1)  # be polite with the APIs


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    hourly = ",".join(OPEN_METEO_HOURLY)

    # REE demand (hourly, peninsular): normal day and DST fall-back day (25 hours)
    save(
        "ree_demand_2024-01-15.json",
        ree_day("demanda/evolucion", "2024-01-15", "hour", PENINSULAR),
        200,
    )
    save(
        "ree_demand_2024-10-27_dst.json",
        ree_day("demanda/evolucion", "2024-10-27", "hour", PENINSULAR),
        200,
    )

    # REE prices (no geo: PVPC + spot): hourly spot, and quarter-hourly spot on a DST day
    save(
        "ree_prices_2024-01-15.json",
        ree_day("mercados/precios-mercados-tiempo-real", "2024-01-15", "hour", {}),
        200,
    )
    save(
        "ree_prices_2025-10-26_dst_quarter_hourly.json",
        ree_day("mercados/precios-mercados-tiempo-real", "2025-10-26", "hour", {}),
        200,
    )

    # REE balance (daily, peninsular): a day with coal, batteries and "other renewables", and
    # the day of the normal demand fixture (CI loads both so that every day has demand and balance)
    save(
        "ree_balance_2024-01-15.json",
        ree_day("balance/balance-electrico", "2024-01-15", "day", PENINSULAR),
        200,
    )
    save(
        "ree_balance_2024-10-27.json",
        ree_day("balance/balance-electrico", "2024-10-27", "day", PENINSULAR),
        200,
    )

    # REE errors: "no data" is HTTP 502; an out-of-range request is HTTP 400
    save(
        "ree_error_no_data_502.json",
        ree_day("demanda/evolucion", "2030-01-01", "hour", PENINSULAR),
        502,
    )
    save(
        "ree_error_out_of_range_400.json",
        ree_request(
            "demanda/evolucion", "2024-01-01T00:00", "2024-02-29T23:59", "hour", PENINSULAR
        ),
        400,
    )

    # Open-Meteo archive: 8 cities, one UTC day; and an invalid-variable error
    save("open_meteo_2024-01-15.json", open_meteo_day("2024-01-15", hourly), 200)
    save("open_meteo_error_400.json", open_meteo_day("2024-01-15", "not_a_variable"), 400)


if __name__ == "__main__":
    main()
