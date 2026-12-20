-- Every loaded day has exactly the hours the calendar says (23 and 25 on DST days).
-- Spot prices may also be quarter-hourly: four values per hour.
with demand as (

    select 'demand' as dataset, local_date, count(*) as observed
    from {{ ref('stg_ree__demand') }}
    group by local_date

),

pvpc as (

    select 'pvpc' as dataset, local_date, count(*) as observed
    from {{ ref('stg_ree__prices') }}
    where price_type = 'pvpc'
    group by local_date

),

spot as (

    select 'spot' as dataset, local_date, count(*) as observed
    from {{ ref('stg_ree__prices') }}
    where price_type = 'spot'
    group by local_date

),

counts as (

    select * from demand
    union all
    select * from pvpc
    union all
    select * from spot

)

select
    dataset,
    local_date,
    observed,
    {{ expected_hours_in_day('local_date') }} as expected_hours
from counts
where observed != {{ expected_hours_in_day('local_date') }}
  and not (dataset = 'spot' and observed = 4 * {{ expected_hours_in_day('local_date') }})
