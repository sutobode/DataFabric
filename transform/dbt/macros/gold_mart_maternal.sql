{% macro maternal_factors() %}
    {{ return(['mother_age_years', 'mother_education']) }}
{% endmacro %}

{% macro maternal_factor_rows(alias) %}
    CROSS JOIN UNNEST(ARRAY[
        ROW('mother_age_years', CAST({{ alias }}.mother_age_years AS VARCHAR), {{ alias }}.mother_age_status,
            {{ alias }}.mother_age_status IN ('valid', 'imputed') AND {{ alias }}.mother_age_years IS NOT NULL),
        ROW('mother_education', {{ alias }}.mother_education, {{ alias }}.mother_education_status,
            {{ alias }}.is_education_eligible)
    ]) AS r(factor_name, raw_factor_value, factor_status, factor_eligible)
{% endmacro %}

{% macro maternal_counts() %}
    {{ return({
        'n_births': 'COUNT(*)', 'n_preterm': 'COUNT_IF(is_preterm)', 'n_known_ga': 'COUNT(is_preterm)',
        'n_missing_ga': 'COUNT(*) - COUNT(is_preterm)', 'n_lbw': 'COUNT_IF(is_lbw)',
        'n_known_bw': 'COUNT(is_lbw)', 'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)',
        'n_factor_eligible': 'COUNT_IF(factor_eligible)',
        'n_factor_ineligible': 'COUNT_IF(NOT factor_eligible)',
        'n_factor_imputed': "COUNT_IF(factor_eligible AND factor_status = 'imputed')",
        'n_retained_ineligible_value': 'COUNT_IF(NOT factor_eligible AND raw_factor_value IS NOT NULL)'
    }) }}
{% endmacro %}

{% macro maternal_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR factor_name NOT IN ('mother_age_years', 'mother_education')
    OR factor_contract_version IS DISTINCT FROM 'maternal_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_association'
    OR stratum_type NOT IN ('all', 'factor_value')
    OR (stratum_type = 'all' AND (stratum_key <> 'ALL' OR factor_value IS NOT NULL
        OR factor_status IS NOT NULL OR is_factor_eligible IS NOT NULL))
    OR (stratum_type = 'factor_value' AND (
        factor_status IS NULL OR is_factor_eligible IS NULL
        OR factor_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
        OR (is_factor_eligible AND (factor_value IS NULL OR factor_status NOT IN ('valid', 'imputed')))
        OR (NOT is_factor_eligible AND factor_value IS NOT NULL)
        OR stratum_key IS DISTINCT FROM ({{ mart_education_key('factor_value', 'factor_status', 'is_factor_eligible') }})
    ))
    OR n_factor_eligible + n_factor_ineligible <> n_births
    OR n_factor_imputed > n_factor_eligible OR n_retained_ineligible_value > n_factor_ineligible
    {% for name in maternal_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test maternal_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ maternal_violation_predicate() }}
{% endtest %}

{% macro maternal_acceptance() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set model = ref('mart_maternal_risk') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ maternal_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Mart metadata/rate/serving invariant failed') %}
    {% for year in var('mart_years') %}
    {% for factor in maternal_factors() %}
        {# Independent direct projection per factor; no UNNEST from the model under test. #}
        {% set source_sql %}
            SELECT f.is_preterm, f.is_lbw, f.in_us_total, f.in_cohort_resident, f.is_singleton,
                {% if factor == 'mother_age_years' %}
                    CAST(f.mother_age_years AS VARCHAR) AS raw_factor_value,
                    f.mother_age_status AS factor_status,
                    f.mother_age_status IN ('valid', 'imputed') AND f.mother_age_years IS NOT NULL AS factor_eligible
                {% else %}
                    f.mother_education AS raw_factor_value, f.mother_education_status AS factor_status,
                    f.is_education_eligible AS factor_eligible
                {% endif %}
            FROM {{ mart_input('fact_birth_outcome') }} AS f
            WHERE f.data_year = {{ year }} AND f.publication_id = '{{ var("foundation_publication_id") }}'
        {% endset %}
    {% for cohort in mart_cohorts() %}
        {% set predicate %}
            in_us_total
            {% if cohort == 'us_resident_exploratory_v1' %}AND in_cohort_resident{% endif %}
            {% if cohort == 'us_singleton_exploratory_v1' %}AND is_singleton{% endif %}
        {% endset %}
        {% for stratum in ['all', 'factor_value'] %}
            {% set sql %}
                WITH source_values AS ({{ source_sql }}), expected AS (
                    SELECT
                        {% if stratum == 'factor_value' %}
                            CASE WHEN factor_eligible THEN raw_factor_value END AS factor_value,
                            factor_status AS status, factor_eligible AS eligible,
                        {% endif %}
                        {% for name, expression in maternal_counts().items() %}
                            {{ expression }} AS {{ name }}{{ ',' if not loop.last }}
                        {% endfor %}
                    FROM source_values WHERE {{ predicate }}
                    {% if stratum == 'factor_value' %}GROUP BY 1, 2, 3{% endif %}
                ), actual AS (
                    SELECT * FROM {{ model }} WHERE data_year = {{ year }} AND factor_name = '{{ factor }}'
                        AND cohort_id = '{{ cohort }}' AND stratum_type = '{{ stratum }}'
                )
                SELECT a.data_year FROM actual AS a FULL OUTER JOIN expected AS e ON
                    {% if stratum == 'all' %}TRUE{% else %}
                        a.factor_value IS NOT DISTINCT FROM e.factor_value AND a.factor_status IS NOT DISTINCT FROM e.status
                        AND a.is_factor_eligible IS NOT DISTINCT FROM e.eligible
                    {% endif %}
                WHERE a.data_year IS NULL
                    {% for name in maternal_counts() %}OR a.{{ name }} IS DISTINCT FROM COALESCE(e.{{ name }}, CAST(0 AS BIGINT)){% endfor %}
                LIMIT 1
            {% endset %}
            {% do gold_assert_empty(sql, 'Maternal exact aggregate mismatch: ' ~ year ~ '/' ~ cohort ~ '/' ~ factor ~ '/' ~ stratum) %}
        {% endfor %}
        {% set sql %}
            WITH source_values AS ({{ source_sql }}), expected AS (
                SELECT 'all' AS stratum_type, 'ALL' AS stratum_key, CAST(NULL AS VARCHAR) AS factor_value,
                    CAST(NULL AS VARCHAR) AS status, CAST(NULL AS BOOLEAN) AS eligible
                UNION ALL
                SELECT DISTINCT 'factor_value',
                    CASE WHEN factor_eligible THEN 'eligible:' || factor_status || ':' || raw_factor_value
                        ELSE 'status:' || factor_status END,
                    CASE WHEN factor_eligible THEN raw_factor_value END, factor_status, factor_eligible
                FROM source_values
            ), actual AS (
                SELECT stratum_type, stratum_key, factor_value, factor_status, is_factor_eligible FROM {{ model }}
                WHERE data_year = {{ year }} AND factor_name = '{{ factor }}' AND cohort_id = '{{ cohort }}'
            )
            (SELECT * FROM expected EXCEPT SELECT * FROM actual)
            UNION ALL (SELECT * FROM actual EXCEPT SELECT * FROM expected)
        {% endset %}
        {% do gold_assert_empty(sql, 'Maternal factor/status spine mismatch') %}
        {% set sql %}
            WITH rolled AS (
                SELECT {% for name in maternal_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                FROM {{ model }} WHERE data_year = {{ year }} AND cohort_id = '{{ cohort }}'
                    AND factor_name = '{{ factor }}' AND stratum_type = 'factor_value'
            )
            SELECT a.data_year FROM {{ model }} AS a CROSS JOIN rolled AS r
            WHERE a.data_year = {{ year }} AND a.cohort_id = '{{ cohort }}'
                AND a.factor_name = '{{ factor }}' AND a.stratum_type = 'all' AND (
                    {% for name in maternal_counts() %}a.{{ name }} IS DISTINCT FROM r.{{ name }}{{ ' OR ' if not loop.last }}{% endfor %}
                )
        {% endset %}
        {% do gold_assert_empty(sql, 'Maternal count-based roll-up mismatch') %}
    {% endfor %}
    {% endfor %}
    {{ log('Maternal exact reconciliation passed: ' ~ year, info=true) }}
    {% endfor %}
    {% if var('mart_mode') == 'fixture' %}
        {% set sql %}
            SELECT * FROM {{ model }} WHERE stratum_type = 'all' AND (
                (cohort_id = 'us_all_exploratory_v1' AND (n_births <> 6 OR n_known_ga <> 4
                    OR n_known_bw <> 4 OR n_factor_eligible <> 4 OR n_factor_ineligible <> 2
                    OR n_factor_imputed <> 1 OR n_retained_ineligible_value <> 1 OR ptb_pct <> 25 OR lbw_pct <> 25))
                OR (cohort_id <> 'us_all_exploratory_v1' AND (n_births <> 4 OR n_known_ga <> 3 OR n_known_bw <> 3))
                OR n_preterm <> 1 OR n_lbw <> 1
            )
        {% endset %}
        {% do gold_assert_empty(sql, 'Hand-calculated maternal totals failed') %}
        {% set sql %}
            SELECT * FROM {{ model }} WHERE factor_name = 'mother_age_years'
                AND cohort_id = 'us_all_exploratory_v1' AND (
                    (stratum_key IN ('eligible:valid:12', 'eligible:valid:50') AND n_births <> 1)
                    OR (stratum_key = 'eligible:valid:30' AND (ptb_pct IS DISTINCT FROM DOUBLE '0' OR lbw_pct IS DISTINCT FROM DOUBLE '0'))
                    OR (stratum_key = 'eligible:imputed:30' AND (n_births <> 1 OR is_structural_zero
                        OR ptb_pct IS NOT NULL OR lbw_pct IS NOT NULL OR n_factor_imputed <> 1))
                    OR (stratum_key = 'eligible:valid:40' AND (NOT is_structural_zero OR n_births <> 0))
                    OR (stratum_key = 'status:not_reported' AND (factor_value IS NOT NULL
                        OR is_factor_eligible OR n_births <> 1 OR n_retained_ineligible_value <> 1))
                )
        {% endset %}
        {% do gold_assert_empty(sql, 'Age boundary/status/zero fixture failed') %}
    {% endif %}
    {{ log('Maternal descriptive acceptance passed; not published', info=true) }}
{% endmacro %}
