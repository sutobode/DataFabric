{#- Gate G00 (docs/silver/contract.md 2.2, 8): for every processed year and file, Bronze has
    exactly one active _source_version and every error-level Bronze DQ check on the active
    _batch_id succeeded. Disabled when running on synthetic fixture tables. -#}
{{ config(enabled=(var('nchs_source_prefix', '') == '')) }}

{%- set years = var('data_years') | join(', ') -%}

WITH active_batches AS (
    SELECT
        data_year,
        'nchs__natality_us' AS table_name,
        count(DISTINCT _source_version) AS n_versions,
        arbitrary(_batch_id) AS batch_id
    FROM {{ source('bronze', 'nchs__natality_us') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
    UNION ALL
    SELECT
        data_year,
        'nchs__natality_territories' AS table_name,
        count(DISTINCT _source_version) AS n_versions,
        arbitrary(_batch_id) AS batch_id
    FROM {{ source('bronze', 'nchs__natality_territories') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
),

dq_summary AS (
    SELECT
        batch_id,
        count_if(severity = 'error') AS n_error_checks,
        count_if(severity = 'error' AND NOT success) AS n_failed_errors
    FROM {{ source('bronze', '_dq_results') }}
    WHERE table_name IN ('nchs__natality_us', 'nchs__natality_territories')
    GROUP BY batch_id
)

SELECT
    a.data_year,
    a.table_name,
    a.n_versions,
    a.batch_id,
    coalesce(d.n_error_checks, 0) AS n_error_checks,
    coalesce(d.n_failed_errors, 0) AS n_failed_errors
FROM active_batches AS a
LEFT JOIN dq_summary AS d ON a.batch_id = d.batch_id
WHERE
    a.n_versions <> 1
    OR coalesce(d.n_error_checks, 0) = 0
    OR coalesce(d.n_failed_errors, 0) > 0
