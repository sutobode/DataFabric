{#- Internal staging, step 1 of 2 (not part of the Silver interface, contract 1.1).
    The only model that scans Bronze NCHS Natality, exactly once per year: the full-row
    SHA-256 needs every source column, and one scan of a year (~20 MB Parquet files) stays far
    below Trino's 512 MB query memory, while scanning it three times did not.
    Keeps only the raw columns used downstream plus the row hash. -#}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
) }}

{%- set years = var('data_years') | join(', ') -%}
{%- set raw_columns = nchs_raw_columns() -%}
{%- set sources = [
    ('us', source('bronze', 'nchs__natality_us')),
    ('territories', source('bronze', 'nchs__natality_territories')),
] -%}

WITH unioned AS (
    {%- for kind, rel in sources %}
        SELECT
            '{{ kind }}' AS source_file_kind,
            b.data_year,
            b._source_version,
            b._source_file,
            b._batch_id,
            {{ nchs_row_sha256(rel, 'b') }} AS row_sha256,
            {%- for c in raw_columns %}
                b.{{ c }}{% if not loop.last %},{% endif %}
            {%- endfor %}
        FROM {{ rel }} AS b
        WHERE b.data_year IN ({{ years }})
        {% if not loop.last %}UNION ALL{% endif %}
    {%- endfor %}
),

hashed AS (
    SELECT
        unioned.*,
        from_big_endian_64(substr(unioned.row_sha256, 1, 8)) AS row_hash64
    FROM unioned
)

SELECT * FROM hashed
