{{
    config(
        materialized='incremental',
        unique_key='local_date',
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns'
    )
}}
-- Grain: one row per local day: demand, prices, weather and the generation mix.
-- `*_hours` columns say how many hours each average is based on: weather is published by UTC
-- day, so the last local day can have fewer weather hours than demand hours.
with hourly as (

    select
        local_date,
        count(*) as demand_hours,
        sum(demand_mwh) as demand_mwh,
        count(spot_price_eur_mwh) as price_hours,
        avg(spot_price_eur_mwh) as avg_spot_price_eur_mwh,
        -- average price paid per MWh actually consumed
        sum(spot_price_eur_mwh * demand_mwh) / nullif(sum(demand_mwh) filter (where spot_price_eur_mwh is not null), 0)
            as demand_weighted_spot_price_eur_mwh,
        avg(pvpc_price_eur_mwh) as avg_pvpc_price_eur_mwh,
        count(temperature_c) as weather_hours,
        avg(temperature_c) as avg_temperature_c,
        min(temperature_c) as min_temperature_c,
        max(temperature_c) as max_temperature_c,
        avg(cloud_cover_pct) as avg_cloud_cover_pct,
        avg(wind_speed_100m_kmh) as avg_wind_speed_100m_kmh,
        avg(shortwave_radiation_wm2) as avg_shortwave_radiation_wm2,
        sum(precipitation_mm) as total_precipitation_mm
    from {{ ref('int_energy_hourly_joined') }}
    group by local_date

),

generation as (

    select * from {{ ref('int_generation_pivoted') }}

)

select
    hourly.local_date,
    {{ expected_hours_in_day('hourly.local_date') }}::int as hours_in_day,
    hourly.demand_hours,
    hourly.demand_mwh,
    hourly.price_hours,
    hourly.avg_spot_price_eur_mwh,
    hourly.demand_weighted_spot_price_eur_mwh,
    hourly.avg_pvpc_price_eur_mwh,
    hourly.weather_hours,
    hourly.avg_temperature_c,
    hourly.min_temperature_c,
    hourly.max_temperature_c,
    hourly.avg_cloud_cover_pct,
    hourly.avg_wind_speed_100m_kmh,
    hourly.avg_shortwave_radiation_wm2,
    hourly.total_precipitation_mm,
    generation.total_generation_mwh,
    generation.renewable_mwh,
    generation.non_renewable_mwh,
    generation.renewable_mwh / nullif(generation.total_generation_mwh, 0) as renewable_share,
    generation.wind_mwh,
    generation.solar_pv_mwh,
    generation.hydro_mwh,
    generation.nuclear_mwh,
    generation.combined_cycle_mwh,
    generation.coal_mwh,
    generation.cogeneration_mwh
from hourly
left join generation on hourly.local_date = generation.local_date

{% if is_incremental() %}
where hourly.local_date >= (select max(local_date) from {{ this }}) - {{ var('lookback_days') }}
{% endif %}
