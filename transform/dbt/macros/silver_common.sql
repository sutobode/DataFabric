{#- Helpers shared by the multi-source Silver models and tests (contract 0.3.0). -#}

{#- Latest _source_version of a Bronze table: API sources keep every load as a full
    snapshot, Silver reads the newest one (docs/sources/<source>.md section 7). -#}
{% macro latest_source_version(table) -%}
    (SELECT max(lv._source_version) FROM {{ source('bronze', table) }} AS lv)
{%- endmacro %}

{#- (value column, status column) pairs of a relation: every <col>_status whose <col> exists.
    Empty at parse time (no connection). -#}
{% macro status_column_pairs(relation) -%}
    {%- set pairs = [] -%}
    {%- if execute -%}
        {%- set names = adapter.get_columns_in_relation(relation) | map(attribute='name') | list -%}
        {%- for c in names if c.endswith('_status') and c[:-7] in names -%}
            {%- do pairs.append((c[:-7], c)) -%}
        {%- endfor -%}
    {%- endif -%}
    {{ return(pairs) }}
{%- endmacro %}
