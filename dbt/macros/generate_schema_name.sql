{# Use "clean" and "report" as written instead of dbt's default "clean_report". #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}
