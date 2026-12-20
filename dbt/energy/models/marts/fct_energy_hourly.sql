{{
    config(
        materialized='incremental',
        unique_key='hour_start_at',
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns'
    )
}}
-- Grain: one row per hour. Incremental: each run replaces the last `lookback_days` days (so
-- weather or prices that arrive later fill their hours) and adds the new ones.
select
    hour_start_at,
    local_date,
    extract(hour from hour_start_at at time zone 'Europe/Madrid')::int as local_hour,
    demand_mwh,
    spot_price_eur_mwh,
    pvpc_price_eur_mwh,
    temperature_c,
    relative_humidity_pct,
    cloud_cover_pct,
    wind_speed_100m_kmh,
    shortwave_radiation_wm2,
    precipitation_mm
from {{ ref('int_energy_hourly_joined') }}

{% if is_incremental() %}
where local_date >= (select max(local_date) from {{ this }}) - {{ var('lookback_days') }}
{% endif %}
