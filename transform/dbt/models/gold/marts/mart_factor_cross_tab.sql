{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH aggregated AS (
    SELECT data_year, cohort_id,
        {% for name in cross_tab_dimensions() %}{{ name }},{% endfor %}
        {% for name in cross_tab_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
    FROM {{ ref('int_cross_tab_partial') }}
    WHERE data_year = CAST('__MART_YEAR__' AS INTEGER)
    GROUP BY 1, 2{% for index in range(3, 17) %}, {{ index }}{% endfor %}
)
SELECT
    {{ mart_metadata() }},
    CAST({{ var('extended_maternal_snapshot', 0) }} AS BIGINT) AS silver_maternal_snapshot_id,
    CAST('cross_tab_descriptive_0.1.0' AS VARCHAR) AS pair_contract_version,
    CAST('descriptive_association' AS VARCHAR) AS analysis_kind,
    aggregated.*,
    {{ mart_rates_policy() }}
FROM aggregated
