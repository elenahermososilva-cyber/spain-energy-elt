-- The balance is internally consistent (tolerance: 1 MWh per day):
--   renewable technologies           = "Renewable generation"      (10299)
--   non-renewable technologies       = "Non-renewable generation"  (10298)
--   renewable + non-renewable        = "Total generation"          (10296)
with by_day as (

    select
        balance_date,
        sum(value_mwh) filter (where group_name = 'Renewable' and series_id != '10299') as renewable_parts,
        sum(value_mwh) filter (where series_id = '10299') as renewable_total,
        sum(value_mwh) filter (where group_name = 'Non-renewable' and series_id != '10298') as non_renewable_parts,
        sum(value_mwh) filter (where series_id = '10298') as non_renewable_total,
        sum(value_mwh) filter (where series_id = '10296') as total_generation
    from {{ ref('stg_ree__balance') }}
    group by balance_date

)

select *
from by_day
where abs(renewable_parts - renewable_total) > 1
   or abs(non_renewable_parts - non_renewable_total) > 1
   or abs(renewable_total + non_renewable_total - total_generation) > 1
