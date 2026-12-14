{% macro extended_outcome_counts() %}
    {{ return({
        'n_births': 'COUNT(*)',
        'n_lbw': 'COUNT_IF(is_lbw)',
        'n_vlbw': 'COUNT_IF(is_vlbw)',
        'n_elbw': 'COUNT_IF(is_elbw)',
        'n_known_bw': 'COUNT(is_lbw)',
        'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)'
    }) }}
{% endmacro %}

{% macro extended_outcome_rates_policy() %}
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct,
    CAST(n_vlbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS vlbw_pct,
    CAST(n_elbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS elbw_pct,
    n_births = 0 AS is_structural_zero,
    CAST('OPEN_M4' AS VARCHAR) AS cohort_approval_status,
    CAST('OPEN_M4_M6' AS VARCHAR) AS suppression_policy_status,
    CAST(NULL AS INTEGER) AS suppression_threshold,
    CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving
{% endmacro %}

{% macro extended_outcome_preflight() %}
    {% do mart_preflight() %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT record_key
            FROM {{ mart_input('fact_birth_outcome') }}
            WHERE data_year = {{ year }}
                AND publication_id = '{{ var("foundation_publication_id") }}'
                AND (
                    is_lbw IS DISTINCT FROM (birth_weight_g < 2500)
                    OR is_vlbw IS DISTINCT FROM (birth_weight_g < 1500)
                    OR is_elbw IS DISTINCT FROM (birth_weight_g < 1000)
                    OR (is_lbw IS NULL) IS DISTINCT FROM (birth_weight_g IS NULL)
                    OR (is_vlbw IS NULL) IS DISTINCT FROM (birth_weight_g IS NULL)
                    OR (is_elbw IS NULL) IS DISTINCT FROM (birth_weight_g IS NULL)
                    OR (is_elbw AND NOT is_vlbw)
                    OR (is_vlbw AND NOT is_lbw)
                )
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Extended outcome threshold/NULL/nesting mismatch: ' ~ year) %}
    {% endfor %}
{% endmacro %}

{% macro extended_outcome_violation_predicate() %}
    publication_id IS DISTINCT FROM '{{ var("mart_publication_id", "") }}'
    OR foundation_publication_id IS DISTINCT FROM '{{ var("foundation_publication_id", "") }}'
    OR foundation_fact_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }}
    OR foundation_month_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('dim_birth_month', 0) }}
    OR foundation_education_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('dim_mother_education', 0) }}
    OR foundation_input_kind IS DISTINCT FROM '{{ var("mart_mode", "fixture") }}'
    OR kpi_contract_version IS DISTINCT FROM 'exploratory_0.1.0'
    OR outcome_contract_version IS DISTINCT FROM 'birth_weight_outcome_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_rate'
    OR cohort_id NOT IN ('us_all_exploratory_v1', 'us_resident_exploratory_v1', 'us_singleton_exploratory_v1')
    OR data_year NOT IN (2021, 2022, 2023, 2024)
    OR period_type NOT IN ('annual', 'monthly')
    OR (period_type = 'annual' AND (period_key <> 'ANNUAL'
        OR birth_month_key IS NOT NULL OR birth_month IS NOT NULL))
    OR (period_type = 'monthly' AND (period_key <> CAST(birth_month_key AS VARCHAR)
        OR birth_month_key IS NULL OR birth_month NOT BETWEEN 1 AND 12))
    OR n_elbw > n_vlbw OR n_vlbw > n_lbw OR n_lbw > n_known_bw
    OR n_known_bw > n_births OR n_known_bw + n_missing_bw <> n_births
    OR lbw_pct IS DISTINCT FROM (CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0))
    OR vlbw_pct IS DISTINCT FROM (CAST(n_vlbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0))
    OR elbw_pct IS DISTINCT FROM (CAST(n_elbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0))
    OR is_structural_zero IS DISTINCT FROM (n_births = 0)
    OR cohort_approval_status IS DISTINCT FROM 'OPEN_M4'
    OR suppression_policy_status IS DISTINCT FROM 'OPEN_M4_M6'
    OR suppression_threshold IS NOT NULL OR is_suppressed IS NOT NULL
    OR is_safe_for_public_serving IS DISTINCT FROM FALSE
    {% for name in extended_outcome_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test extended_outcome_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ extended_outcome_violation_predicate() }}
{% endtest %}

{% macro extended_outcome_acceptance() %}
    {% do extended_outcome_preflight() %}
    {% set model = ref('mart_birth_weight_outcome') %}
    {% set sql %}
        SELECT * FROM {{ model }} WHERE {{ extended_outcome_violation_predicate() }} LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Extended outcome metadata/rate/nesting invariant failed') %}
    {% for year in var('mart_years') %}
        {% set sql %}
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
                WHERE f.data_year = {{ year }}
                    AND f.publication_id = '{{ var("foundation_publication_id") }}'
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
                WHERE d.birth_year = {{ year }}
                    AND d.publication_id = '{{ var("foundation_publication_id") }}'
            ), expected AS (
                SELECT CAST({{ year }} AS INTEGER) AS data_year, s.*,
                    {% for name in extended_outcome_counts() %}
                        COALESCE(a.{{ name }}, CAST(0 AS BIGINT)) AS {{ name }}{{ ',' if not loop.last }}
                    {% endfor %}
                FROM spine AS s LEFT JOIN aggregated AS a
                    ON s.cohort_id = a.cohort_id AND s.period_type = a.period_type
                    AND s.period_key = a.period_key
            ), actual AS (
                SELECT * FROM {{ model }} WHERE data_year = {{ year }}
            )
            SELECT COALESCE(a.cohort_id, e.cohort_id)
            FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.cohort_id = e.cohort_id
                AND a.period_type = e.period_type AND a.period_key = e.period_key
            WHERE a.cohort_id IS NULL OR e.cohort_id IS NULL
                OR a.birth_month_key IS DISTINCT FROM e.birth_month_key
                OR a.birth_month IS DISTINCT FROM e.birth_month
                {% for name in extended_outcome_counts() %}
                OR a.{{ name }} IS DISTINCT FROM e.{{ name }}
                {% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Extended outcome exact reconciliation failed: ' ~ year) %}
        {% set sql %}
            WITH monthly AS (
                SELECT cohort_id,
                    {% for name in extended_outcome_counts() %}
                        SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}
                    {% endfor %}
                FROM {{ model }}
                WHERE data_year = {{ year }} AND period_type = 'monthly'
                GROUP BY cohort_id
            )
            SELECT cohort_id
            FROM {{ model }} AS a INNER JOIN monthly AS m USING (cohort_id)
            WHERE a.data_year = {{ year }} AND a.period_type = 'annual'
                AND (
                    {% for name in extended_outcome_counts() %}
                        a.{{ name }} IS DISTINCT FROM m.{{ name }}{{ ' OR ' if not loop.last }}
                    {% endfor %}
                )
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Extended outcome monthly-to-annual roll-up failed: ' ~ year) %}
    {% endfor %}
    {{ log('Extended outcome acceptance passed; descriptive and unpublished', info=true) }}
{% endmacro %}
