-- One row per hour: the weather of the 8 cities averaged into a single "Spain" value,
-- weighted by population (seed `weather_locations`). `locations_count` shows how many cities
-- contributed, so an incomplete hour can be detected.
with weather as (

    select * from {{ ref('stg_open_meteo__weather_hourly') }}

),

locations as (

    select * from {{ ref('weather_locations') }}

)

select
    weather.period_start_at as hour_start_at,
    count(*) as locations_count,
    sum(weather.temperature_c * locations.population) / sum(locations.population) as temperature_c,
    sum(weather.relative_humidity_pct * locations.population) / sum(locations.population) as relative_humidity_pct,
    sum(weather.cloud_cover_pct * locations.population) / sum(locations.population) as cloud_cover_pct,
    sum(weather.wind_speed_100m_kmh * locations.population) / sum(locations.population) as wind_speed_100m_kmh,
    sum(weather.shortwave_radiation_wm2 * locations.population) / sum(locations.population) as shortwave_radiation_wm2,
    sum(weather.precipitation_mm * locations.population) / sum(locations.population) as precipitation_mm
from weather
inner join locations on weather.location_key = locations.location_key
group by weather.period_start_at
