-- One row per price type and period: PVPC (hourly) and spot market (hourly, then every
-- 15 minutes). Periods are kept as delivered; intermediate models aggregate to hours.
with source as (

    select * from {{ source('raw', 'ree_prices') }}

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
        case series_id
            when '1001' then 'pvpc'
            when '600' then 'spot'
        end as price_type,
        (reading ->> 'datetime')::timestamptz as period_start_at,
        (reading ->> 'value')::numeric as price_eur_mwh,
        _source_date as source_date,
        _ingested_at as ingested_at
    from readings

)

select
    series_id,
    price_type,
    period_start_at,
    (period_start_at at time zone 'Europe/Madrid')::date as local_date,
    price_eur_mwh,
    source_date,
    ingested_at
from renamed
