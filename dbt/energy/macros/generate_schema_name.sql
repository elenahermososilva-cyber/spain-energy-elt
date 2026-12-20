{#
  By default dbt names schemas "<target schema>_<custom schema>" (analytics_staging).
  Use the custom schema as is, so the layers are called exactly staging, intermediate
  and marts.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
