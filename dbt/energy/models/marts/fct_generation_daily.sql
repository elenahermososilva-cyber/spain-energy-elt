-- One row per day and technology (long format, ready for a stacked chart of the mix).
select
    balance.balance_date as local_date,
    technology.series_id,
    technology.technology_name,
    technology.is_renewable,
    balance.value_mwh as generation_mwh
from {{ ref('stg_ree__balance') }} as balance
inner join {{ ref('dim_technology') }} as technology
    on balance.series_id = technology.series_id
