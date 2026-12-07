{#- Use +schema as-is (silver / gold) instead of dbt's default "<target>_<custom>" naming.
    var('table_prefix', '') lets integration tests build isolated zz_* tables in silver. -#}
-- noqa: disable=LT02
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}

{% macro generate_alias_name(custom_alias_name=none, node=none) -%}
    {{ var('table_prefix', '') ~ (custom_alias_name or node.name) }}
{%- endmacro %}
