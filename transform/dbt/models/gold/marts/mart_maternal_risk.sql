{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH factors AS (
    SELECT f.is_preterm, f.is_lbw, f.in_us_total, f.in_cohort_resident, f.is_singleton, r.*
    FROM {{ mart_input('fact_birth_outcome') }} AS f {{ maternal_factor_rows('f') }}
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
), cohorts AS (
    SELECT * FROM {{ mart_cohort_rows() }} AS c(cohort_id)
), categorized AS (
    SELECT f.*, c.cohort_id, s.stratum_type,
        CASE WHEN s.stratum_type = 'all' THEN 'ALL'
            ELSE {{ mart_education_key('raw_factor_value', 'factor_status', 'factor_eligible') }} END AS stratum_key
    FROM factors AS f CROSS JOIN cohorts AS c CROSS JOIN (VALUES ('all'), ('factor_value')) AS s(stratum_type)
    WHERE CASE c.cohort_id
        {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
    END
), aggregated AS (
    SELECT factor_name, cohort_id, stratum_type, stratum_key,
        {% for name, expression in maternal_counts().items() %}{{ expression }} AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
    FROM categorized GROUP BY 1, 2, 3, 4
), categories AS (
    SELECT DISTINCT factor_name,
        {{ mart_education_key('raw_factor_value', 'factor_status', 'factor_eligible') }} AS stratum_key,
        CASE WHEN factor_eligible THEN raw_factor_value END AS factor_value,
        factor_status, factor_eligible AS is_factor_eligible
    FROM factors
), spine AS (
    SELECT c.cohort_id, f.factor_name, 'all' AS stratum_type, 'ALL' AS stratum_key,
        CAST(NULL AS VARCHAR) AS factor_value, CAST(NULL AS VARCHAR) AS factor_status,
        CAST(NULL AS BOOLEAN) AS is_factor_eligible
    FROM cohorts AS c CROSS JOIN (VALUES ('mother_age_years'), ('mother_education')) AS f(factor_name)
    UNION ALL
    SELECT c.cohort_id, f.factor_name, 'factor_value', f.stratum_key, f.factor_value, f.factor_status,
        f.is_factor_eligible FROM cohorts AS c CROSS JOIN categories AS f
), filled AS (
    SELECT CAST('__MART_YEAR__' AS INTEGER) AS data_year, s.*,
        {% for name in maternal_counts() %}COALESCE(a.{{ name }}, CAST(0 AS BIGINT)) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
    FROM spine AS s LEFT JOIN aggregated AS a ON s.factor_name = a.factor_name
        AND s.cohort_id = a.cohort_id AND s.stratum_type = a.stratum_type AND s.stratum_key = a.stratum_key
)
SELECT {{ mart_metadata() }}, CAST('maternal_descriptive_0.1.0' AS VARCHAR) AS factor_contract_version,
    CAST('descriptive_association' AS VARCHAR) AS analysis_kind, filled.*, {{ mart_rates_policy() }} FROM filled
