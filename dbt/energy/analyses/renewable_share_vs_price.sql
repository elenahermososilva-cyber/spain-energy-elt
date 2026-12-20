-- Does a higher renewable share mean cheaper electricity? Average demand-weighted spot price
-- by band of renewable share. Run with `dbt compile --select renewable_share_vs_price` and
-- paste the compiled SQL from target/compiled in any SQL client.
select
    floor(renewable_share * 10) * 10 as renewable_share_from_pct,
    count(*) as days,
    round(avg(demand_weighted_spot_price_eur_mwh), 1) as avg_spot_price_eur_mwh
from {{ ref('fct_energy_daily') }}
where renewable_share is not null
  and demand_weighted_spot_price_eur_mwh is not null
group by 1
order by 1
