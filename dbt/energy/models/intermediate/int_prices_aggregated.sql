-- One row per hour with the two prices side by side. The spot price comes in hourly,
-- repeated or quarter-hourly periods depending on the date: averaging the periods inside each
-- hour gives one value per hour in every case. Hours are cut on the UTC epoch so the result
-- does not depend on the session time zone (all offsets are whole hours).
with prices as (

    select
        price_type,
        to_timestamp(floor(extract(epoch from period_start_at) / 3600) * 3600) as hour_start_at,
        price_eur_mwh
    from {{ ref('stg_ree__prices') }}

),

hourly as (

    select
        hour_start_at,
        price_type,
        avg(price_eur_mwh) as price_eur_mwh
    from prices
    group by hour_start_at, price_type

)

select
    hour_start_at,
    max(price_eur_mwh) filter (where price_type = 'spot') as spot_price_eur_mwh,
    max(price_eur_mwh) filter (where price_type = 'pvpc') as pvpc_price_eur_mwh
from hourly
group by hour_start_at
