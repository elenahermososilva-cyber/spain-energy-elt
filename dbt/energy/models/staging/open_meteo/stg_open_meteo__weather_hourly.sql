-- One row per city and hour. The response is a list with one entry per city, in the order
-- stored in `_locations`; each entry holds parallel arrays (one value per hour). Both lists
-- are unnested with their position (`with ordinality`, 1-based) to put the pieces together.
with source as (

    select * from {{ source('open_meteo', 'open_meteo_weather') }}

),

cities as (

    select
        source._source_date,
        source._ingested_at,
        source._locations[city.position] as location_key,
        city.entry
    from source
    cross join lateral jsonb_array_elements(source.payload) with ordinality as city(entry, position)

),

hours as (

    select
        cities._source_date,
        cities._ingested_at,
        cities.location_key,
        cities.entry -> 'hourly' as hourly,
        hour.time_text,
        hour.position
    from cities
    cross join lateral jsonb_array_elements_text(cities.entry -> 'hourly' -> 'time')
        with ordinality as hour(time_text, position)

)

select
    location_key,
    -- Requested with timezone=GMT, so the text is a UTC time without offset.
    (time_text::timestamp at time zone 'UTC') as period_start_at,
    (hourly -> 'temperature_2m' ->> (position::int - 1))::numeric as temperature_c,
    (hourly -> 'relative_humidity_2m' ->> (position::int - 1))::numeric as relative_humidity_pct,
    (hourly -> 'cloud_cover' ->> (position::int - 1))::numeric as cloud_cover_pct,
    (hourly -> 'wind_speed_100m' ->> (position::int - 1))::numeric as wind_speed_100m_kmh,
    (hourly -> 'shortwave_radiation' ->> (position::int - 1))::numeric as shortwave_radiation_wm2,
    (hourly -> 'precipitation' ->> (position::int - 1))::numeric as precipitation_mm,
    _source_date as source_date,
    _ingested_at as ingested_at
from hours
