{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH cohorts AS (
    SELECT * FROM {{ mart_cohort_rows() }} AS c(cohort_id)
), categorized AS (
    SELECT f.is_preterm, f.is_lbw, f.mother_education, f.mother_education_status,
        f.is_education_eligible, c.cohort_id, s.stratum_type,
        CASE WHEN s.stratum_type = 'all' THEN 'ALL'
            ELSE {{ mart_education_key('f.mother_education', 'f.mother_education_status', 'f.is_education_eligible') }} END AS stratum_key,
        CASE WHEN s.stratum_type = 'education' AND f.is_education_eligible
            THEN f.mother_education END AS education_code,
        CASE WHEN s.stratum_type = 'education' THEN f.mother_education_status END AS education_status,
        CASE WHEN s.stratum_type = 'education' THEN f.is_education_eligible END AS category_eligible
    FROM {{ mart_input('fact_birth_outcome') }} AS f
    CROSS JOIN cohorts AS c CROSS JOIN (VALUES ('all'), ('education')) AS s(stratum_type)
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
        AND CASE c.cohort_id
            {% for cohort in mart_cohorts() %}
                WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}
            {% endfor %}
        END
), aggregated AS (
    SELECT cohort_id, stratum_type, stratum_key,
        {% for name, expression in mart_counts().items() %}
            {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM categorized GROUP BY 1, 2, 3
), categories AS (
    SELECT DISTINCT
        {{ mart_education_key('education_code', 'education_status', 'is_education_eligible') }} AS stratum_key,
        CASE WHEN is_education_eligible THEN education_code END AS education_code,
        education_status, is_education_eligible
    FROM {{ mart_input('dim_mother_education') }}
    WHERE data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND publication_id = '{{ var("foundation_publication_id", "") }}'
), spine AS (
    SELECT c.cohort_id, 'all' AS stratum_type, 'ALL' AS stratum_key,
        CAST(NULL AS VARCHAR) AS education_code, CAST(NULL AS VARCHAR) AS education_status,
        CAST(NULL AS BOOLEAN) AS is_education_eligible
    FROM cohorts AS c
    UNION ALL
    SELECT c.cohort_id, 'education', e.stratum_key, e.education_code, e.education_status,
        e.is_education_eligible FROM cohorts AS c CROSS JOIN categories AS e
), filled AS (
    SELECT CAST('__MART_YEAR__' AS INTEGER) AS data_year, s.*,
        {% for name in mart_counts() %}
            COALESCE(a.{{ name }}, CAST(0 AS BIGINT)) AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM spine AS s LEFT JOIN aggregated AS a
        ON s.cohort_id = a.cohort_id AND s.stratum_type = a.stratum_type AND s.stratum_key = a.stratum_key
)
SELECT {{ mart_metadata() }}, filled.*, {{ mart_rates_policy() }} FROM filled
