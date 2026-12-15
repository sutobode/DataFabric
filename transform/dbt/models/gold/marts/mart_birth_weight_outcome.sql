{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH cohorts AS (
    SELECT * FROM {{ mart_cohort_rows() }} AS c(cohort_id)
), periods AS (
    SELECT * FROM (VALUES ('annual'), ('monthly')) AS p(period_type)
), aggregated AS (
    SELECT c.cohort_id, p.period_type,
        CASE WHEN p.period_type = 'annual' THEN 'ANNUAL'
            ELSE CAST(f.birth_month_key AS VARCHAR) END AS period_key,
        CASE WHEN p.period_type = 'monthly' THEN f.birth_month_key END AS birth_month_key,
        {% for name, expression in extended_outcome_counts().items() %}
            {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM {{ mart_input('fact_birth_outcome') }} AS f
    CROSS JOIN cohorts AS c CROSS JOIN periods AS p
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
        AND CASE c.cohort_id
            {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
        END
    GROUP BY 1, 2, 3, 4
), spine AS (
    SELECT c.cohort_id, 'annual' AS period_type, 'ANNUAL' AS period_key,
        CAST(NULL AS INTEGER) AS birth_month_key, CAST(NULL AS INTEGER) AS birth_month
    FROM cohorts AS c
    UNION ALL
    SELECT c.cohort_id, 'monthly', CAST(d.birth_month_key AS VARCHAR),
        d.birth_month_key, d.birth_month
    FROM cohorts AS c CROSS JOIN {{ mart_input('dim_birth_month') }} AS d
    WHERE d.birth_year = CAST('__MART_YEAR__' AS INTEGER)
        AND d.publication_id = '{{ var("foundation_publication_id", "") }}'
), filled AS (
    SELECT CAST('__MART_YEAR__' AS INTEGER) AS data_year, s.*,
        {% for name in extended_outcome_counts() %}
            COALESCE(a.{{ name }}, CAST(0 AS BIGINT)) AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM spine AS s LEFT JOIN aggregated AS a
        ON s.cohort_id = a.cohort_id AND s.period_type = a.period_type
        AND s.period_key = a.period_key
)
SELECT {{ mart_metadata() }},
    CAST('birth_weight_outcome_descriptive_0.1.0' AS VARCHAR) AS outcome_contract_version,
    CAST('descriptive_rate' AS VARCHAR) AS analysis_kind,
    filled.*,
    {{ extended_outcome_rates_policy() }}
FROM filled
