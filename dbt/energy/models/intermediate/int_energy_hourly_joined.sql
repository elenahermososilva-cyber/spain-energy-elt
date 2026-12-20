-- One row per hour of demand, with the prices and the weather of that hour. Demand drives the
-- grain; prices and weather are left joined because they are published at other times, so an
-- hour can have demand but no weather yet (null, never a dropped row).
with demand as (

    select
        period_start_at as hour_start_at,
        local_date,
        demand_mwh
    from {{ ref('stg_ree__demand') }}

),

prices as (

    select * from {{ ref('int_prices_aggregated') }}

),

weather as (

    select * from {{ ref('int_weather_weighted') }}

)

select
    demand.hour_start_at,
    demand.local_date,
    demand.demand_mwh,
    prices.spot_price_eur_mwh,
    prices.pvpc_price_eur_mwh,
    weather.locations_count as weather_locations_count,
    weather.temperature_c,
    weather.relative_humidity_pct,
    weather.cloud_cover_pct,
    weather.wind_speed_100m_kmh,
    weather.shortwave_radiation_wm2,
    weather.precipitation_mm
from demand
left join prices on demand.hour_start_at = prices.hour_start_at
left join weather on demand.hour_start_at = weather.hour_start_at
