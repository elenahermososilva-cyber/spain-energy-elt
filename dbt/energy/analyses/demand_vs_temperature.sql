-- How does daily demand change with temperature? Demand per degree band, split by weekday /
-- weekend because the weekend baseline is lower. Only days with a full weather record count.
select
    floor(avg_temperature_c / 5) * 5 as temperature_from_c,
    is_weekend,
    count(*) as days,
    round(avg(demand_mwh)) as avg_daily_demand_mwh
from {{ ref('fct_energy_daily') }} as daily
inner join {{ ref('dim_date') }} as dates on daily.local_date = dates.date_day
where daily.weather_hours = daily.hours_in_day
group by 1, 2
order by 1, 2
