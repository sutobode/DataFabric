{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_cross_tab_partial', schema=var('mart_schema', 'gold_test_unconfigured')) }}

SELECT f.data_year, CAST('__CROSS_TAB_BUCKET__' AS VARCHAR) AS key_bucket, c.cohort_id,
    x.pair_name,
    x.left_factor_name, x.left_factor_type, x.left_source_variable,
    CASE WHEN x.left_eligible THEN x.raw_left_value END AS left_value,
    x.left_status, x.left_eligible AS is_left_eligible,
    x.right_factor_name, x.right_factor_type, x.right_source_variable,
    CASE WHEN x.right_eligible THEN x.raw_right_value END AS right_value,
    x.right_status, x.right_eligible AS is_right_eligible,
    'left=' || CASE WHEN x.left_eligible
        THEN 'eligible:' || x.left_status || ':' || x.raw_left_value
        ELSE 'status:' || x.left_status END
    || '|right=' || CASE WHEN x.right_eligible
        THEN 'eligible:' || x.right_status || ':' || x.raw_right_value
        ELSE 'status:' || x.right_status END AS stratum_key,
    {% for name, expression in cross_tab_counts().items() %}{{ expression }} AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
FROM {{ mart_input('fact_birth_outcome') }} AS f
INNER JOIN {{ extended_maternal_input() }} AS m
    ON f.data_year = m.data_year AND FROM_HEX(f.record_key) = FROM_HEX(m.record_key)
{{ cross_tab_pair_rows('f', 'm') }}
CROSS JOIN {{ mart_cohort_rows() }} AS c(cohort_id)
WHERE f.data_year = CAST('__CROSS_TAB_YEAR__' AS INTEGER)
    AND m.data_year = CAST('__CROSS_TAB_YEAR__' AS INTEGER)
    AND SUBSTR(f.record_key, 1, 1) = '__CROSS_TAB_BUCKET__'
    AND SUBSTR(m.record_key, 1, 1) = '__CROSS_TAB_BUCKET__'
    AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
    AND CASE c.cohort_id
        {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
    END
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17
