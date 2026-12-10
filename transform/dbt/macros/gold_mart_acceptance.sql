{% macro mart_common_violation_predicate() %}
    publication_id IS DISTINCT FROM '{{ var("mart_publication_id", "") }}'
    OR foundation_publication_id IS DISTINCT FROM '{{ var("foundation_publication_id", "") }}'
    OR foundation_fact_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }}
    OR foundation_month_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('dim_birth_month', 0) }}
    OR foundation_education_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('dim_mother_education', 0) }}
    OR foundation_input_kind IS DISTINCT FROM '{{ var("mart_mode", "fixture") }}'
    OR kpi_contract_version IS DISTINCT FROM 'exploratory_0.1.0'
    OR cohort_id NOT IN ('us_all_exploratory_v1', 'us_resident_exploratory_v1', 'us_singleton_exploratory_v1')
    OR data_year NOT IN (2021, 2022, 2023, 2024)
    OR cohort_approval_status IS DISTINCT FROM 'OPEN_M4'
    OR suppression_policy_status IS DISTINCT FROM 'OPEN_M4_M6'
    OR suppression_threshold IS NOT NULL OR is_suppressed IS NOT NULL
    OR is_safe_for_public_serving IS DISTINCT FROM FALSE
    OR is_structural_zero IS DISTINCT FROM (n_births = 0)
    OR ptb_pct IS DISTINCT FROM (CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0))
    OR lbw_pct IS DISTINCT FROM (CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0))
    OR n_preterm > n_known_ga OR n_known_ga > n_births
    OR n_lbw > n_known_bw OR n_known_bw > n_births
    OR n_known_ga + n_missing_ga <> n_births OR n_known_bw + n_missing_bw <> n_births
{% endmacro %}

{% macro mart_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR n_education_eligible + n_education_ineligible <> n_births
    OR n_education_imputed > n_education_eligible
    OR n_retained_ineligible_code > n_education_ineligible
    {% for name in mart_counts() %} OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test mart_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ mart_violation_predicate() }}
{% endtest %}

{% macro mart_acceptance() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set annual = ref('mart_ptb_lbw_rate') %}
    {% set trend = ref('mart_birth_trend') %}
    {% for model in [annual, trend] %}
        {% set sql %}SELECT * FROM {{ model }} WHERE {{ mart_violation_predicate() }} LIMIT 1{% endset %}
        {% do gold_assert_empty(sql, 'Mart metadata/rate/serving invariant failed') %}
    {% endfor %}
    {% for year in var('mart_years') %}
    {% for cohort in mart_cohorts() %}
        {# Independently scan the pinned fact per cohort/year. No join of large input tables. #}
        {% set predicate %}
            f.data_year = {{ year }} AND f.publication_id = '{{ var("foundation_publication_id") }}'
            AND f.in_us_total
            {% if cohort == 'us_resident_exploratory_v1' %}AND f.in_cohort_resident{% endif %}
            {% if cohort == 'us_singleton_exploratory_v1' %}AND f.is_singleton{% endif %}
        {% endset %}
        {% for grain in ['all', 'education', 'month'] %}
            {% set sql %}
                WITH expected AS (
                    SELECT
                        {% if grain == 'education' %}
                            CASE WHEN is_education_eligible THEN mother_education END AS code,
                            mother_education_status AS status, is_education_eligible AS eligible,
                        {% elif grain == 'month' %}birth_month_key,{% endif %}
                        {% for name, expression in mart_counts().items() %}
                            {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
                        {% endfor %}
                    FROM {{ mart_input('fact_birth_outcome') }} AS f WHERE {{ predicate }}
                    {% if grain == 'education' %}GROUP BY 1, 2, 3{% elif grain == 'month' %}GROUP BY 1{% endif %}
                ), actual AS (
                    SELECT * FROM {{ trend if grain == 'month' else annual }}
                    WHERE data_year = {{ year }} AND cohort_id = '{{ cohort }}'
                    {% if grain != 'month' %}AND stratum_type = '{{ grain }}'{% endif %}
                )
                SELECT a.data_year FROM actual AS a FULL OUTER JOIN expected AS e ON
                    {% if grain == 'all' %}TRUE
                    {% elif grain == 'month' %}a.birth_month_key = e.birth_month_key
                    {% else %}
                        a.education_code IS NOT DISTINCT FROM e.code
                        AND a.education_status IS NOT DISTINCT FROM e.status
                        AND a.is_education_eligible IS NOT DISTINCT FROM e.eligible
                    {% endif %}
                WHERE a.data_year IS NULL
                    {% for name in mart_counts() %}
                        OR a.{{ name }} IS DISTINCT FROM COALESCE(e.{{ name }}, CAST(0 AS BIGINT))
                    {% endfor %}
                LIMIT 1
            {% endset %}
            {% do gold_assert_empty(sql, 'Exact aggregate reconciliation failed: ' ~ year ~ '/' ~ cohort ~ '/' ~ grain) %}
        {% endfor %}
        {% set sql %}
            WITH expected AS (
                SELECT 'all' AS stratum_type, 'ALL' AS stratum_key,
                    CAST(NULL AS VARCHAR) AS code, CAST(NULL AS VARCHAR) AS status, CAST(NULL AS BOOLEAN) AS eligible
                UNION ALL
                SELECT DISTINCT 'education',
                    CASE WHEN is_education_eligible THEN 'eligible:' || education_status || ':' || education_code
                        ELSE 'status:' || education_status END,
                    CASE WHEN is_education_eligible THEN education_code END, education_status, is_education_eligible
                FROM {{ mart_input('dim_mother_education') }} WHERE data_year = {{ year }}
                    AND publication_id = '{{ var("foundation_publication_id") }}'
            ), actual AS (
                SELECT stratum_type, stratum_key, education_code, education_status, is_education_eligible
                FROM {{ annual }} WHERE data_year = {{ year }} AND cohort_id = '{{ cohort }}'
            )
            (SELECT * FROM expected EXCEPT SELECT * FROM actual)
            UNION ALL (SELECT * FROM actual EXCEPT SELECT * FROM expected)
        {% endset %}
        {% do gold_assert_empty(sql, 'Annual spine/category coverage mismatch') %}
        {% set sql %}
            WITH expected AS (
                SELECT birth_month_key, birth_month FROM {{ mart_input('dim_birth_month') }}
                WHERE birth_year = {{ year }} AND publication_id = '{{ var("foundation_publication_id") }}'
            ), actual AS (
                SELECT birth_month_key, birth_month FROM {{ trend }}
                WHERE data_year = {{ year }} AND cohort_id = '{{ cohort }}'
            )
            (SELECT * FROM expected EXCEPT SELECT * FROM actual)
            UNION ALL (SELECT * FROM actual EXCEPT SELECT * FROM expected)
        {% endset %}
        {% do gold_assert_empty(sql, 'Year/month coverage mismatch') %}
        {% for grain in ['education', 'month'] %}
            {% set sql %}
                WITH rolled AS (
                    SELECT {% for name in mart_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                    FROM {{ trend if grain == 'month' else annual }}
                    WHERE data_year = {{ year }} AND cohort_id = '{{ cohort }}'
                    {% if grain == 'education' %}AND stratum_type = 'education'{% endif %}
                )
                SELECT a.data_year FROM {{ annual }} AS a CROSS JOIN rolled AS r
                WHERE a.data_year = {{ year }} AND a.cohort_id = '{{ cohort }}' AND a.stratum_type = 'all'
                    AND (
                        {% for name in mart_counts() %}
                            a.{{ name }} IS DISTINCT FROM r.{{ name }}{{ ' OR ' if not loop.last }}
                        {% endfor %}
                    )
            {% endset %}
            {% do gold_assert_empty(sql, 'Count-based roll-up mismatch') %}
        {% endfor %}
    {% endfor %}
    {{ log('Mart exact reconciliation passed: ' ~ year, info=true) }}
    {% endfor %}
    {% if var('mart_mode') == 'fixture' %}
        {% set sql %}
            SELECT * FROM {{ annual }} WHERE stratum_type = 'all' AND (
                (cohort_id = 'us_all_exploratory_v1' AND (n_births <> 6 OR n_known_ga <> 4 OR n_known_bw <> 4
                    OR ptb_pct <> 25 OR lbw_pct <> 25 OR n_retained_ineligible_code <> 1))
                OR (cohort_id <> 'us_all_exploratory_v1' AND (n_births <> 4 OR n_known_ga <> 3 OR n_known_bw <> 3))
                OR n_preterm <> 1 OR n_lbw <> 1
            )
        {% endset %}
        {% do gold_assert_empty(sql, 'Hand-calculated cohort fixture mismatch') %}
        {% set sql %}
            SELECT * FROM {{ trend }} WHERE
                (birth_month = 3 AND (NOT is_structural_zero OR n_births <> 0 OR ptb_pct IS NOT NULL OR lbw_pct IS NOT NULL))
                OR (birth_month = 2 AND (is_structural_zero OR n_preterm <> 0 OR n_lbw <> 0
                    OR ptb_pct IS DISTINCT FROM DOUBLE '0' OR lbw_pct IS DISTINCT FROM DOUBLE '0'))
        {% endset %}
        {% do gold_assert_empty(sql, 'Structural-zero/zero-numerator fixture mismatch') %}
        {% set sql %}
            SELECT * FROM {{ annual }} WHERE cohort_id = 'us_all_exploratory_v1' AND (
                (stratum_key = 'eligible:imputed:3' AND (n_births <> 1 OR is_structural_zero
                    OR n_known_ga <> 0 OR n_known_bw <> 0 OR ptb_pct IS NOT NULL OR lbw_pct IS NOT NULL))
                OR (stratum_key = 'status:not_reported' AND (education_code IS NOT NULL OR is_education_eligible
                    OR n_births <> 1 OR n_retained_ineligible_code <> 1))
                OR (stratum_key = 'eligible:valid:6' AND n_births <> 3)
            )
        {% endset %}
        {% do gold_assert_empty(sql, 'Education/missing-denominator fixture mismatch') %}
    {% endif %}
    {{ log('Mart acceptance passed; unpublished and public-serving ineligible', info=true) }}
{% endmacro %}
