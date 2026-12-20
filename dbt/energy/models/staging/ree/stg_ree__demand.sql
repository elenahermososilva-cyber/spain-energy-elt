-- One row per hour of demand. Flattens included[].attributes.values[] of the API response.
with source as (

    select * from {{ source('raw', 'ree_demand') }}

),

series as (

    select
        source._source_date,
        source._ingested_at,
        item.value as series
    from source
    cross join lateral jsonb_array_elements(source.payload -> 'included') as item(value)

),

readings as (

    select
        series._source_date,
        series._ingested_at,
        series.series ->> 'id' as series_id,
        reading.value as reading
    from series
    cross join lateral jsonb_array_elements(series.series -> 'attributes' -> 'values') as reading(value)

),

renamed as (

    select
        series_id,
        -- REE sends local time with its UTC offset; timestamptz stores the exact instant.
        (reading ->> 'datetime')::timestamptz as period_start_at,
        (reading ->> 'value')::numeric as demand_mwh,
        _source_date as source_date,
        _ingested_at as ingested_at
    from readings

)

select
    series_id,
    period_start_at,
    (period_start_at at time zone 'Europe/Madrid')::date as local_date,
    demand_mwh,
    source_date,
    ingested_at
from renamed
