-- One row per day and series of the electricity balance. The set of series changes from
-- day to day, so the model is in long format (one row per series, not one column).
-- Subtotals (e.g. "Renewable generation") are rows too: do not sum them with their parts.
with source as (

    select * from {{ source('raw', 'ree_balance') }}

),

series_groups as (

    select
        source._source_date,
        source._ingested_at,
        item.value as series_group
    from source
    cross join lateral jsonb_array_elements(source.payload -> 'included') as item(value)

),

series as (

    select
        series_groups._source_date,
        series_groups._ingested_at,
        series_groups.series_group ->> 'type' as group_name,
        item.value as series
    from series_groups
    cross join lateral jsonb_array_elements(series_groups.series_group -> 'attributes' -> 'content') as item(value)

),

readings as (

    select
        series._source_date,
        series._ingested_at,
        series.group_name,
        series.series ->> 'id' as series_id,
        series.series ->> 'type' as series_name,
        reading.value as reading
    from series
    cross join lateral jsonb_array_elements(series.series -> 'attributes' -> 'values') as reading(value)

)

select
    series_id,
    series_name,
    group_name,
    -- Daily values are stamped at local midnight: the first 10 characters are the local day.
    left(reading ->> 'datetime', 10)::date as balance_date,
    (reading ->> 'value')::numeric as value_mwh,
    _source_date as source_date,
    _ingested_at as ingested_at
from readings
