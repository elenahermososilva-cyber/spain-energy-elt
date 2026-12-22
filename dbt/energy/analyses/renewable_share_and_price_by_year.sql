-- Is the renewable share the whole story behind the price? Compare years: the share barely
-- moves while the average price does, because gas prices, demand and the interconnections
-- matter too. Only days with both a generation balance and a spot price count.
select
    extract(year from local_date)::int as year,
    count(*) as days,
    round(avg(renewable_share) * 100, 1) as avg_renewable_share_pct,
    round(avg(demand_weighted_spot_price_eur_mwh), 1) as avg_spot_price_eur_mwh
from {{ ref('fct_energy_daily') }}
where renewable_share is not null
  and demand_weighted_spot_price_eur_mwh is not null
group by 1
order by 1
