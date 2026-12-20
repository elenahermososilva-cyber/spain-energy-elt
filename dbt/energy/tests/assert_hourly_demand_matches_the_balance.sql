-- Reconciliation between two endpoints: the sum of the hourly demand of a day equals the
-- "Demand at busbars" (series 10297) of the daily balance. Tolerance: 1 MWh.
with hourly as (

    select local_date, sum(demand_mwh) as hourly_mwh
    from {{ ref('stg_ree__demand') }}
    group by local_date

),

daily as (

    select balance_date, value_mwh as balance_mwh
    from {{ ref('stg_ree__balance') }}
    where series_id = '10297'

)

select
    coalesce(hourly.local_date, daily.balance_date) as day,
    hourly.hourly_mwh,
    daily.balance_mwh
from hourly
full outer join daily on hourly.local_date = daily.balance_date
where hourly.local_date is null          -- a day is missing in one of the two datasets
   or daily.balance_date is null
   or abs(hourly.hourly_mwh - daily.balance_mwh) > 1
