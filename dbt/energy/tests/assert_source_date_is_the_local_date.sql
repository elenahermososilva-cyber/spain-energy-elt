-- The raw partition (`_source_date`) must be the local day of every value it contains.
-- This is what lets the ingestion replace one day at a time without touching its neighbours.
select 'demand' as dataset, source_date, local_date as value_date
from {{ ref('stg_ree__demand') }}
where source_date != local_date

union all

select 'prices', source_date, local_date
from {{ ref('stg_ree__prices') }}
where source_date != local_date

union all

select 'balance', source_date, balance_date
from {{ ref('stg_ree__balance') }}
where source_date != balance_date
