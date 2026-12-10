{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH cohorts AS (
    SELECT * FROM {{ mart_cohort_rows() }} AS c(cohort_id)
), aggregated AS (
    SELECT c.cohort_id, f.birth_month_key,
        {% for name, expression in mart_counts().items() %}
            {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM {{ mart_input('fact_birth_outcome') }} AS f CROSS JOIN cohorts AS c
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
        AND CASE c.cohort_id
            {% for cohort in mart_cohorts() %}
                WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}
            {% endfor %}
        END
    GROUP BY 1, 2
), spine AS (
    SELECT c.cohort_id, d.birth_month_key, d.birth_month
    FROM {{ mart_input('dim_birth_month') }} AS d CROSS JOIN cohorts AS c
    WHERE d.birth_year = CAST('__MART_YEAR__' AS INTEGER)
        AND d.publication_id = '{{ var("foundation_publication_id", "") }}'
), filled AS (
    SELECT CAST('__MART_YEAR__' AS INTEGER) AS data_year, s.*,
        {% for name in mart_counts() %}
            COALESCE(a.{{ name }}, CAST(0 AS BIGINT)) AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM spine AS s LEFT JOIN aggregated AS a
        ON s.cohort_id = a.cohort_id AND s.birth_month_key = a.birth_month_key
)
SELECT {{ mart_metadata() }}, filled.*, {{ mart_rates_policy() }} FROM filled
