-- One row per day: the long balance pivoted to one column per main technology, plus the
-- renewable / non-renewable subtotals REE publishes. A technology REE does not report on a
-- day produced nothing that day, hence the coalesce to 0 (subtotals are always reported).
with balance as (

    select * from {{ ref('stg_ree__balance') }}

)

select
    balance_date as local_date,
    sum(value_mwh) filter (where series_id = '10299') as renewable_mwh,
    sum(value_mwh) filter (where series_id = '10298') as non_renewable_mwh,
    sum(value_mwh) filter (where series_id = '10296') as total_generation_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '10291'), 0) as wind_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '1458'), 0) as solar_pv_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '10288'), 0) as hydro_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '1446'), 0) as nuclear_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '1454'), 0) as combined_cycle_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '10289'), 0) as coal_mwh,
    coalesce(sum(value_mwh) filter (where series_id = '10293'), 0) as cogeneration_mwh
from balance
group by balance_date
