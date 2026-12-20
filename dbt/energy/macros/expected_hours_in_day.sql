{#
  Number of hours a local (Europe/Madrid) calendar day really has: 24, or 23 / 25 on the
  days the clocks change. Computed by the database from the time zone rules, not hardcoded.
#}
{% macro expected_hours_in_day(local_date) -%}
    (
        extract(
            epoch from
            ((({{ local_date }} + 1)::timestamp) at time zone 'Europe/Madrid')
            - (({{ local_date }}::timestamp) at time zone 'Europe/Madrid')
        ) / 3600
    )
{%- endmacro %}
