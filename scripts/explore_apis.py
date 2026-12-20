# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx"]
# ///
"""Reproducible exploration of the source APIs (milestone M1).

Each check prints the evidence behind a statement in ``docs/data-contract.md``.
Re-run it to verify that the contract still holds:

    uv run scripts/explore_apis.py

It makes ~20 small requests with a 1-second pause between them.
"""

import time
from collections import Counter
from datetime import date, timedelta

import httpx

REE_BASE = "https://apidatos.ree.es/en/datos"
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
PENINSULAR = {"geo_trunc": "electric_system", "geo_limit": "peninsular", "geo_ids": "8741"}

DEMAND = "demanda/evolucion"
PRICES = "mercados/precios-mercados-tiempo-real"
BALANCE = "balance/balance-electrico"

MADRID = {"latitude": 40.4168, "longitude": -3.7038}


def ree(widget: str, start: str, end: str, trunc: str, geo: dict[str, str]) -> httpx.Response:
    params = {"start_date": start, "end_date": end, "time_trunc": trunc, **geo}
    response = httpx.get(f"{REE_BASE}/{widget}", params=params, timeout=120)
    time.sleep(1)  # the API does not document rate limits: be polite
    return response


def ree_day(widget: str, day: str, trunc: str, geo: dict[str, str]) -> httpx.Response:
    return ree(widget, f"{day}T00:00", f"{day}T23:59", trunc, geo)


def ree_error(response: httpx.Response) -> str:
    error = response.json()["errors"][0]
    return f"HTTP {response.status_code}: {error.get('description') or error.get('detail')}"


def series_counts(response: httpx.Response) -> str:
    parts = []
    for item in response.json()["included"]:
        values = item["attributes"]["values"]
        minutes = sorted(Counter(v["datetime"][14:16] for v in values))
        parts.append(f"{item['type']}: {len(values)} values (minutes {minutes})")
    return " | ".join(parts)


def section(title: str) -> None:
    print(f"\n=== {title}")


def check_geo_and_granularity() -> None:
    section("Hourly data requires the peninsular electric system")
    print("demand, hour, national  ->", ree_error(ree_day(DEMAND, "2024-01-15", "hour", {})))
    r = ree_day(DEMAND, "2024-01-15", "hour", PENINSULAR)
    print("demand, hour, peninsular->", r.status_code, series_counts(r))
    print(
        "balance, hour, peninsular->", ree_error(ree_day(BALANCE, "2024-01-15", "hour", PENINSULAR))
    )


def check_dst() -> None:
    section("DST days: 23 and 25 hourly values, local time with UTC offset")
    for day in ("2024-03-31", "2024-10-27"):
        values = ree_day(DEMAND, day, "hour", PENINSULAR).json()["included"][0]["attributes"][
            "values"
        ]
        stamps = [v["datetime"][11:16] + v["datetime"][-6:] for v in values]
        print(f"{day}: {len(values)} values, first hours {stamps[:4]}")


def check_range_limit() -> None:
    section("Max range per request at hour level")
    r = ree(DEMAND, "2024-01-01T00:00", "2024-01-31T23:59", "hour", PENINSULAR)
    print("31 days ->", r.status_code, series_counts(r))
    print(
        "60 days ->",
        ree_error(ree(DEMAND, "2024-01-01T00:00", "2024-02-29T23:59", "hour", PENINSULAR)),
    )


def check_no_data_and_errors() -> None:
    section("Missing data is reported as HTTP 502 (not a server outage)")
    future = (date.today() + timedelta(days=30)).isoformat()
    print(f"future day {future} ->", ree_error(ree_day(DEMAND, future, "hour", PENINSULAR)))
    print(
        "end < start ->",
        ree_error(ree(DEMAND, "2024-01-10T00:00", "2024-01-09T23:59", "hour", PENINSULAR)),
    )


def check_latency() -> None:
    section("Publication latency (last days available today)")
    today = date.today()
    for widget, trunc, geo in (
        (DEMAND, "hour", PENINSULAR),
        (PRICES, "hour", {}),
        (BALANCE, "day", PENINSULAR),
    ):
        row = []
        for offset in (-1, 0, 1, 2, 3):
            day = (today - timedelta(days=offset)).isoformat()
            status = ree_day(widget, day, trunc, geo).status_code
            row.append(f"D{-offset:+d}={'ok' if status == 200 else status}")
        print(f"{widget:<40} {' '.join(row)}")


def check_prices() -> None:
    section("Prices: PVPC hourly; spot market price hourly, then quarter-hourly")
    for day in ("2024-01-15", "2025-10-26", "2026-03-29"):
        print(day, "->", series_counts(ree_day(PRICES, day, "hour", {})))
    print("peninsular geo ->", series_counts(ree_day(PRICES, "2024-01-15", "hour", PENINSULAR)))


def check_balance() -> None:
    section("Balance: technologies grouped by renewable / non-renewable; set varies by day")
    for day in ("2024-10-27", "2026-12-18"):
        included = ree_day(BALANCE, day, "day", PENINSULAR).json()["included"]
        techs = {
            c["type"]: c["attributes"]["values"][0]["value"]
            for group in included
            for c in group["attributes"]["content"]
        }
        groups = [(g["type"], len(g["attributes"]["content"])) for g in included]
        print(f"{day}: groups {groups}")
        renewable = [
            c for g in included if g["type"] == "Renewable" for c in g["attributes"]["content"]
        ]
        parts = sum(
            c["attributes"]["values"][0]["value"]
            for c in renewable
            if c["type"] != "Renewable generation"
        )
        total = techs["Renewable generation"]
        print(
            f"   sum of renewable technologies = {parts:.1f} | 'Renewable generation' = {total:.1f}"
        )


def check_open_meteo() -> None:
    section("Open-Meteo archive: request in GMT; Europe/Madrid hides the DST repeated hour")
    for tz in ("GMT", "Europe/Madrid"):
        params = {
            **MADRID,
            "start_date": "2024-10-27",
            "end_date": "2024-10-27",
            "hourly": "temperature_2m",
            "timezone": tz,
        }
        body = httpx.get(OPEN_METEO_ARCHIVE, params=params, timeout=120).json()
        time.sleep(1)
        hours = body["hourly"]["time"]
        print(
            f"tz={tz:<14} values={len(hours)} utc_offset_seconds={body['utc_offset_seconds']} "
            f"first hours={hours[:4]}"
        )

    section("Open-Meteo archive: multiple locations per request, grid-snapped coordinates")
    params = {
        "latitude": "40.4168,41.3874",
        "longitude": "-3.7038,2.1686",
        "start_date": "2024-01-15",
        "end_date": "2024-01-15",
        "hourly": "temperature_2m",
        "timezone": "GMT",
    }
    body = httpx.get(OPEN_METEO_ARCHIVE, params=params, timeout=120).json()
    time.sleep(1)
    for loc in body:
        lat, lon = loc["latitude"], loc["longitude"]
        print(f"returned lat/lon {lat:.4f},{lon:.4f} elevation {loc['elevation']}")

    section("Open-Meteo archive: recent days are already filled (model data, revised later)")
    params = {
        **MADRID,
        "start_date": (date.today() - timedelta(days=3)).isoformat(),
        "end_date": date.today().isoformat(),
        "hourly": "temperature_2m",
        "timezone": "GMT",
    }
    body = httpx.get(OPEN_METEO_ARCHIVE, params=params, timeout=120).json()
    per_day = Counter(
        t[:10]
        for t, v in zip(body["hourly"]["time"], body["hourly"]["temperature_2m"], strict=True)
        if v is not None
    )
    print("non-null hourly values per day:", dict(per_day))


if __name__ == "__main__":
    check_geo_and_granularity()
    check_dst()
    check_range_limit()
    check_no_data_and_errors()
    check_latency()
    check_prices()
    check_balance()
    check_open_meteo()
