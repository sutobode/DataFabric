{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_extended_partial', schema=var('mart_schema', 'gold_test_unconfigured')) }}

SELECT f.data_year, CAST('__EXTENDED_BUCKET__' AS VARCHAR) AS key_bucket, c.cohort_id,
    x.factor_name, x.source_variable, x.factor_semantics,
    CASE WHEN x.factor_eligible THEN 'eligible:' || x.factor_status || ':' || x.raw_factor_value
        ELSE 'status:' || x.factor_status END AS stratum_key,
    CASE WHEN x.factor_eligible THEN x.raw_factor_value END AS category_code,
    x.factor_status, x.factor_eligible AS is_factor_eligible,
    {% for name, expression in anthropometry_counts().items() %}
    {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
    {% endfor %}
FROM {{ mart_input('fact_birth_outcome') }} AS f
INNER JOIN {{ extended_maternal_input() }} AS m
    ON f.data_year = m.data_year AND FROM_HEX(f.record_key) = FROM_HEX(m.record_key)
{{ anthropometry_factor_rows('m') }}
CROSS JOIN {{ mart_cohort_rows() }} AS c(cohort_id)
WHERE f.data_year = CAST('__EXTENDED_YEAR__' AS INTEGER)
    AND m.data_year = CAST('__EXTENDED_YEAR__' AS INTEGER)
    AND SUBSTR(f.record_key, 1, 1) = '__EXTENDED_BUCKET__'
    AND SUBSTR(m.record_key, 1, 1) = '__EXTENDED_BUCKET__'
    AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
    AND CASE c.cohort_id
        {% for cohort in mart_cohorts() %}
            WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}
        {% endfor %}
    END
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
