{#- Gate G13 (docs/silver/contract.md 8): Bronze NCHS tables expose every raw column Silver
    relies on, and year-specific layout columns match the year (F_FACILITY up to 2021,
    F_BFACIL from 2022). Disabled when running on synthetic fixture tables. -#}
{{ config(enabled=(var('nchs_source_prefix', '') == '')) }}

{%- set years = var('data_years') | join(', ') -%}
{%- set expected_cols = nchs_raw_columns() -%}

WITH expected AS (
    SELECT col_name
    FROM UNNEST(ARRAY[{{ sql_list(expected_cols) }}]) AS t (col_name)
),

present_us AS (
    SELECT lower(column_name) AS col_name
    FROM lakehouse.information_schema.columns
    WHERE table_schema = 'bronze' AND table_name = 'nchs__natality_us'
),

present_ps AS (
    SELECT lower(column_name) AS col_name
    FROM lakehouse.information_schema.columns
    WHERE table_schema = 'bronze' AND table_name = 'nchs__natality_territories'
),

missing_cols AS (
    SELECT
        'missing_column_us' AS issue,
        e.col_name AS detail
    FROM expected AS e
    LEFT JOIN present_us AS p ON e.col_name = p.col_name
    WHERE p.col_name IS NULL
    UNION ALL
    SELECT
        'missing_column_territories' AS issue,
        e.col_name AS detail
    FROM expected AS e
    LEFT JOIN present_ps AS p ON e.col_name = p.col_name
    WHERE p.col_name IS NULL
),

layout_drift AS (
    SELECT
        'year_layout_mismatch' AS issue,
        CAST(h.data_year AS VARCHAR) || ':' || h.source_file_kind AS detail
    FROM {{ ref('stg_nchs_natality__hashed') }} AS h
    WHERE
        h.data_year IN ({{ years }})
        AND (
            h.dob_yy IS NULL
            OR h.oegest_comb IS NULL
            OR h.dbwt IS NULL
            OR (h.data_year <= 2021 AND (h.f_facility IS NULL OR h.f_bfacil IS NOT NULL))
            OR (h.data_year >= 2022 AND (h.f_bfacil IS NULL OR h.f_facility IS NOT NULL))
        )
    GROUP BY h.data_year, h.source_file_kind
)

SELECT * FROM missing_cols
UNION ALL
SELECT * FROM layout_drift
