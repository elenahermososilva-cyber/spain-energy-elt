# Data contract

What the pipeline expects from each source API, and the rules the ingestion and the dbt
models follow because of it. Every statement below can be re-checked with
`uv run scripts/explore_apis.py`; real responses are stored in `tests/fixtures/`
(re-download them with `uv run scripts/download_fixtures.py`).

Last verified: 2026-12-20.

## Datasets in scope

| Dataset (landing name) | Source endpoint | Grain | Geography | Available from (D = run day) |
|---|---|---|---|---|
| `ree/demand` | `demanda/evolucion` | 1 hour | Peninsular electric system | D-2 |
| `ree/prices` | `mercados/precios-mercados-tiempo-real` | PVPC: 1 hour · Spot: 1 hour, 15 min since 2025 | Iberian market (no geo filter) | D+1 |
| `ree/balance` | `balance/balance-electrico` | 1 day × technology | Peninsular electric system | D-2 |
| `open_meteo/weather` | Open-Meteo Historical Weather API | 1 hour × city | 8 peninsular cities | D (model data, revised later) |

**Why peninsular**: hourly demand is only published for the peninsular system (the national
scope, which adds the Balearic and Canary Islands, Ceuta and Melilla, rejects `time_trunc=hour`).
The balance is requested with the same scope so that demand and generation are comparable.

**Why two grains**: generation by technology is only published daily, while demand and prices
are hourly. The marts therefore have an hourly fact (demand, prices, weather) and a daily fact
(adds the generation mix and the renewable share).

**Considered and not used**:
`generacion/estructura-generacion` and `generacion/evolucion-renovable-no-renovable`
(daily only, and both are contained in the balance);
`demanda/demanda-tiempo-real` (5-minute real/forecast/scheduled demand: finer than we need).

---

## REE REData API — common behaviour

### Request

```
GET https://apidatos.ree.es/en/datos/{category}/{widget}
    ?start_date=YYYY-MM-DDTHH:MM&end_date=YYYY-MM-DDTHH:MM&time_trunc={hour|day|month|year}
    [&geo_trunc=electric_system&geo_limit=peninsular&geo_ids=8741]
```

- No API key. Rate limits are not documented: the ingestion pauses between requests and
  retries with exponential backoff.
- One request covers at most **744 hours** (31 days) at `time_trunc=hour`; longer ranges
  return HTTP 400 `Request out of range. Max limit at hour level: 744 hours.`
- `end_date` must be later than `start_date` (HTTP 400 otherwise).
- The `/en/` path returns English titles. Titles are **not** stable identifiers (one balance
  group is still called `Almacenamiento`): use the numeric `id` of each series.

### Response format (JSON:API)

```jsonc
{
  "data": { "type": "...", "id": "dem1", "attributes": { "title": "...", "last-update": "...", "description": null } },
  "included": [                       // one element per series
    {
      "type": "Demand", "id": "10297", "groupId": null,
      "attributes": {
        "title": "Demand", "magnitude": null, "composite": false,
        "last-update": "2025-01-28T16:56:22.000+01:00",
        "values": [ { "value": 24231.95, "percentage": 1, "datetime": "2024-01-15T00:00:00.000+01:00" } ]
      }
    }
  ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `included[].id` | string (numeric) | Series identifier, **stable across widgets** (e.g. `10297` = demand at busbars in both the demand and the balance widgets). Natural key. |
| `included[].type` / `attributes.title` | string | Human-readable series name. Not a key. |
| `values[].value` | number | Measure. Unit depends on the dataset (see below). Never null in the observed data. |
| `values[].percentage` | number 0–1 | Share of the value within its group. Only meaningful in the balance. |
| `values[].datetime` | string, ISO 8601 with offset | Start of the period in **Europe/Madrid local time with its UTC offset** (`+01:00` winter, `+02:00` summer). |
| `attributes.last-update` | string, ISO 8601 | Widget-level timestamp. **Not reliable as a freshness marker** (it can be older than the newest value). Freshness uses our own `_ingested_at`. |

### Time zones and daylight saving time

Timestamps are local time with offset, so DST days are represented correctly:

- last Sunday of March: **23** hourly values (`01:00+01:00` is followed by `03:00+02:00`);
- last Sunday of October: **25** hourly values (`02:00+02:00` and `02:00+01:00` both exist).

Rule: **staging converts every timestamp to UTC (`timestamptz`)**. Local date and hour are
derived columns for reporting only. Dropping the offset would create duplicate keys in October.

### Errors

| Situation | HTTP | Body (`errors[0].description`) | Retry? |
|---|---|---|---|
| No data for the requested period (not published yet, or future) | **502** | `There are no data for the selected filters.` | **No** — not an outage |
| Invalid parameter combination (e.g. hourly data with national scope) | 400 | `Bad request. The nacional geo_limit param does not allow the hour time_trunc ...` | No |
| Range too long | 400 | `Request out of range. Max limit at hour level: 744 hours.` | No |
| Timeouts, connection errors, 429, other 5xx | — | — | Yes, with exponential backoff |

The 502 "no data" response also carries `detail: "The requested data is currently unavailable.
Please try again later."`, which is misleading: the client must look at `description` to tell
"no data" apart from a real server error.

### Revisions

REE appears to revise published data long after the fact: the demand of January 2024 shows a
`last-update` of 2025-01-28, and the balance of October 2024 a `last-update` of 2026-01-13.
This is indirect evidence (no value has been observed changing, and `last-update` is a
widget-level field). Ingestion is idempotent per day so that any day can be re-ingested to pick up revisions.

---

## `ree/demand` — hourly demand

- Endpoint: `demanda/evolucion`, `time_trunc=hour`, peninsular scope.
- One series: id `10297` (*Demand*, i.e. demand at busbars).
- **Grain**: one value per hour (23/24/25 per local day).
- **Unit**: MWh in the hour (numerically equal to the average MW over the hour).
- **Reconciliation**: the sum of the hourly values of a day equals the balance's *Demand at
  busbars* (series `10297`) for that day (checked on 2024-10-27: 553,824.9 MWh in both).
- Fixtures: `ree_demand_2024-01-15.json`, `ree_demand_2024-10-27_dst.json` (25 hours).

## `ree/prices` — electricity prices

- Endpoint: `mercados/precios-mercados-tiempo-real`, `time_trunc=hour`, **no geo parameters**
  (with the peninsular scope only PVPC is returned; the spot price belongs to the Iberian market).
- Series:

| id | type | Meaning | Granularity |
|---|---|---|---|
| `1001` | PVPC | Regulated consumer tariff (*Precio Voluntario para el Pequeño Consumidor*) | Hourly |
| `600` | Spot market price | Day-ahead market price (OMIE) | Depends on the period, see below |

- **Spot granularity changes over time**:
  - 2024-01-15: 24 hourly values;
  - 2025-06-15 and 2025-09-30: 96 quarter-hourly values, but the four values of each hour are
    identical (an hourly price repeated);
  - 2025-10-02 onwards: 96 real quarter-hourly prices (92/100 on DST days).
  The number of rows per day therefore does not tell whether the market price was hourly.
- **Unit**: €/MWh. `percentage` is not meaningful (it is PVPC/(PVPC+spot)) and is ignored.
- **Grain in staging**: one row per series and period, as delivered. Intermediate models
  aggregate the spot price to the **hourly average**, so the same logic works before and after
  the change to quarter-hourly periods.
- Prices are published the day before delivery, so D+1 is available on day D.
- Fixtures: `ree_prices_2024-01-15.json` (both hourly), `ree_prices_2025-10-26_dst_quarter_hourly.json`
  (25 PVPC hours, 100 spot quarter-hours).

## `ree/balance` — daily electricity balance

- Endpoint: `balance/balance-electrico`, `time_trunc=day`, peninsular scope
  (`time_trunc=hour` is rejected).
- `included` holds **groups**; each group has `attributes.content`, a list of series with one
  value per day:

| Group (`included[].type`) | Example series (`content[].type`, `id`) |
|---|---|
| `Renewable` | Hydro `10288`, Wind `10291`, Solar photovoltaic `1458`, Thermal solar `1459`, Biofuels `10513`, Other renewables `10292`, Renewable waste `10295`, **Renewable generation (total)** `10299` |
| `Non-renewable` | Nuclear `1446`, Combined cycle `1454`, Coal `10289`, Steam turbine `1451`, Cogeneration `10293`, Non-renewable waste `10294`, **Non-renewable generation (total)** `10298` |
| `Total` | **Total generation** `10296` |
| `Almacenamiento` (storage) | Pumping turbine `1445`, Pumping consumption `1472` (negative), Battery delivery `2180`, Battery charging `2181`, Storage balance `10483` |
| `Demand` | Peninsula–Balearic link `1473`, Cross-border exchange balance `1474`, **Demand at busbars** `10297` |

- **The set of series varies by day** (e.g. Coal, batteries and Other renewables appear on
  2024-10-27 but not on 2026-12-18). Staging is therefore **long format** (one row per day and
  series), never one column per technology. Technology attributes (group, renewable flag,
  display name) come from a dbt seed keyed by series `id`.
- Some series are **subtotals** and must not be summed together with their components:
  `10299` Renewable generation, `10298` Non-renewable generation, `10296` Total generation,
  `10483` Storage balance and `10297` Demand at busbars. The seed flags them by `id`.
- **Unit**: MWh per day (negative values = consumption, e.g. pumping, battery charging, net exports).
- **Reconciliation**: the sum of the renewable technologies equals *Renewable generation*
  (300,493.9 MWh on 2024-10-27).
- Fixture: `ree_balance_2024-10-27.json`.

---

## `open_meteo/weather` — hourly weather

### Request

```
GET https://archive-api.open-meteo.com/v1/archive
    ?latitude={lat1,lat2,...}&longitude={lon1,lon2,...}
    &start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
    &hourly=temperature_2m,relative_humidity_2m,cloud_cover,wind_speed_100m,shortwave_radiation,precipitation
    &timezone=GMT
```

- No API key. Several locations per request (comma-separated coordinates); the response is then
  a **list** with one object per location, in request order.
- **Always `timezone=GMT`**. With `timezone=Europe/Madrid` the API returns 24 local hours without
  offsets on DST days (a 25-hour local day loses one hour silently). With GMT every day has
  exactly 24 UTC hours.
- Coordinates are snapped to the model grid (Madrid 40.4168,-3.7038 → 40.3866,-3.6761) and the
  response includes the grid cell `elevation`. The city key is therefore taken from the request
  order, not from the returned coordinates.

### Locations

Peninsular cities spread across climate zones, because demand follows where people live:
Madrid, Barcelona, Valencia, Sevilla, Zaragoza, Málaga, Bilbao, A Coruña
(`src/energy_pipeline/locations.py`). They are aggregated into a single "Spain" series with
population weights defined as a dbt seed (`dbt/energy/seeds/weather_locations.csv`).

The response carries **no city names**, only the request order. The ingestion therefore stores
that order in an extra column of the raw table, `_locations` (`text[]`), next to the untouched
payload. Staging maps each element of the response to its city with it.

### Rate limits

The free tier allows 600 location-calls per minute, about 5,000 per hour and 10,000 per day
(`x-ratelimit-*` response headers show the minute window). A request for the 8 cities costs 8, so
one day of history costs 8. The ingestion pauses between requests and the weather DAG runs one
day at a time; loading two years of history takes two batches with a break between them.

### Fields

| Field | Unit | Why it matters |
|---|---|---|
| `hourly.time` | ISO 8601, UTC, no offset (`2024-01-15T00:00`) | Join key with REE after converting REE to UTC |
| `temperature_2m` | °C | Heating and cooling demand |
| `relative_humidity_2m` | % | Comfort / cooling demand |
| `cloud_cover` | % | Solar generation |
| `shortwave_radiation` | W/m² | Solar generation |
| `wind_speed_100m` | km/h | Wind generation (turbine hub height) |
| `precipitation` | mm | Hydro (weak, long-term signal) |

Response metadata: `latitude`, `longitude`, `elevation`, `utc_offset_seconds` (0), `timezone`,
`hourly_units`.

### Latency and revisions

The archive already returns values for recent days and even for the current day: they come from
forecast models and are later replaced by reanalysis data. Recent weather is therefore
**preliminary** and is re-ingested by the same look-back window as REE.

### Errors

HTTP 400 with `{"error": true, "reason": "..."}` for invalid parameters, including dates outside
the allowed range (1940-01-01 up to today: a future date is rejected, there is no "no data" case
as in REE). Fixture: `open_meteo_error_400.json`. Rate limiting (HTTP 429) is retried like a
temporary failure.

### Response validation

A response is only stored if it is a list with one entry per requested location, each with
exactly 24 hourly timestamps and every requested variable.

---

## Ingestion rules derived from this contract

1. **Partitioning**: one landing file and one `raw` row per dataset and day:
   `data/raw/<source>/<dataset>/date=YYYY-MM-DD.json`.
   `_source_date` is the **local (Europe/Madrid) day** requested for REE and the **UTC day**
   requested for Open-Meteo. A local day spans two UTC days, so the weather backfill starts one
   day earlier than the REE one (`make backfill` does it).
2. **Schedule**: the daily run ingests **D-2** for every dataset (the latest day for which demand
   and balance exist).
3. **Revisions**: each run also re-ingests a look-back window of recent days; older months are
   refreshed periodically. Idempotent loads (replace the day) make this safe.
4. **Retries**: retry timeouts, connection errors, HTTP 429 and 5xx — except the REE "no data"
   502, which raises a dedicated error and is not retried by the HTTP client.
5. **Raw fidelity**: the landing zone and `raw` store the response body untouched; all
   flattening, typing, unit handling and time-zone conversion happen in dbt.

## Data quality expectations

Implemented as dbt tests in `dbt/energy` (REE checks in M4; weather and marts checks in M5).

- Unique keys: (series id, timestamp UTC) for hourly datasets; (series id, date) for the balance;
  (city, timestamp UTC) for weather.
- Hourly REE datasets have 23, 24 or 25 hours per local day; quarter-hourly spot prices 92, 96 or 100.
- Demand > 0; prices between −500 and 5,000 €/MWh; temperature between −30 and 50 °C;
  `cloud_cover` and `relative_humidity_2m` between 0 and 100.
- Reconciliations: Σ hourly demand = balance *Demand at busbars*; Σ renewable technologies =
  *Renewable generation*.
- Source freshness on `_ingested_at`.

## Open questions

- How often to re-read older months to pick up late revisions (the daily run covers the last
  week, see ADR 0002).
- Exact date on which the spot price switched to 15-minute periods (not needed: intermediate
  models aggregate any sub-hourly price to hourly).
- Whether REE ever returns `null` values (none observed so far): staging will not assume it can't.
