-- One row per generation technology of the REE balance.
select
    series_id,
    technology_name,
    is_renewable
from {{ ref('technologies') }}
