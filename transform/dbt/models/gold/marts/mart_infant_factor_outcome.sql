{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH categorized AS (
    SELECT f.data_year, f.is_preterm, f.is_lbw, c.cohort_id, x.*,
        CASE WHEN x.factor_eligible THEN 'eligible:' || x.factor_status || ':' || x.raw_factor_value
            ELSE 'status:' || x.factor_status END AS stratum_key
    FROM {{ mart_input('fact_birth_outcome') }} AS f
    {{ infant_factor_rows('f') }}
    CROSS JOIN {{ mart_cohort_rows() }} AS c(cohort_id)
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
        AND CASE c.cohort_id
            {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
        END
), aggregated AS (
    SELECT data_year, cohort_id, factor_name, factor_type, source_variable, stratum_key,
        CASE WHEN factor_eligible THEN raw_factor_value END AS factor_value,
        factor_status, factor_eligible AS is_factor_eligible,
        {% for name, expression in extended_counts().items() %}{{ expression }} AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
    FROM categorized GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
)
SELECT {{ mart_metadata() }},
    CAST('infant_descriptive_0.1.0' AS VARCHAR) AS factor_contract_version,
    CAST('descriptive_association' AS VARCHAR) AS analysis_kind,
    aggregated.*, {{ mart_rates_policy() }}
FROM aggregated
