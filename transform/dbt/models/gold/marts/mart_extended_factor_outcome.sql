{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH aggregated AS (
    SELECT data_year, cohort_id, factor_name, factor_type, source_variable, stratum_key,
        factor_value, factor_status, is_factor_eligible,
        {% for name in extended_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
    FROM {{ ref('int_extended_factor_partial') }}
    WHERE data_year = CAST('__MART_YEAR__' AS INTEGER)
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
)
SELECT
    {{ mart_metadata() }},
    CAST({{ var('extended_maternal_snapshot', 0) }} AS BIGINT) AS silver_maternal_snapshot_id,
    CAST('extended_factor_descriptive_0.1.0' AS VARCHAR) AS factor_contract_version,
    CAST('descriptive_association' AS VARCHAR) AS analysis_kind,
    aggregated.*,
    {{ mart_rates_policy() }}
FROM aggregated
