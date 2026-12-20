-- One row per calendar day (Europe/Madrid), generated with a date spine.
with spine as (

    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2024-01-01' as date)",
        end_date="cast('2029-01-01' as date)"
    ) }}

),

days as (

    select date_day::date as date_day from spine

)

select
    date_day,
    extract(year from date_day)::int as year,
    extract(month from date_day)::int as month,
    to_char(date_day, 'FMMonth') as month_name,
    extract(isodow from date_day)::int as iso_day_of_week,
    to_char(date_day, 'FMDay') as day_name,
    extract(isodow from date_day) >= 6 as is_weekend,
    {{ expected_hours_in_day('date_day') }}::int as hours_in_day
from days
