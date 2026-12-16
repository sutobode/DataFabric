{% macro anthropometry_factor_definitions() %}
    {{ return([
        {'name': 'prepregnancy_bmi_recode6', 'value': 'bmi_recode6', 'status': 'bmi_recode6_status', 'source': 'bmi_r', 'semantics': 'source_defined_prepregnancy_bmi'},
        {'name': 'pregnancy_weight_gain_recode5', 'value': 'weight_gain_recode5', 'status': 'weight_gain_recode5_status', 'source': 'wtgain_rec', 'semantics': 'source_defined_absolute_pregnancy_weight_gain'}
    ]) }}
{% endmacro %}

{% macro anthropometry_ref_input() %}
    {% set relation = source('gold_silver', 'ref__nchs_code') %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% set snapshot = var('anthropometry_ref_snapshot', '') | string %}
    {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
        {{ exceptions.raise_compiler_error('Explicit anthropometry reference snapshot required') }}
    {% endif %}
    {{ relation }} FOR VERSION AS OF {{ snapshot }}
{% endmacro %}

{% macro anthropometry_factor_rows(alias) %}
    CROSS JOIN UNNEST(ARRAY[
        {% for factor in anthropometry_factor_definitions() %}
        ROW('{{ factor.name }}', '{{ factor.source }}', '{{ factor.semantics }}',
            CAST({{ alias }}.{{ factor.value }} AS VARCHAR), {{ alias }}.{{ factor.status }},
            {{ alias }}.{{ factor.status }} IN ('valid', 'imputed')
                AND {{ alias }}.{{ factor.value }} IS NOT NULL){{ ',' if not loop.last }}
        {% endfor %}
    ]) AS x(factor_name, source_variable, factor_semantics, raw_factor_value,
        factor_status, factor_eligible)
{% endmacro %}

{% macro anthropometry_counts() %}
    {{ return({
        'n_births': 'COUNT(*)', 'n_preterm': 'COUNT_IF(is_preterm)',
        'n_known_ga': 'COUNT(is_preterm)', 'n_missing_ga': 'COUNT(*) - COUNT(is_preterm)',
        'n_lbw': 'COUNT_IF(is_lbw)', 'n_known_bw': 'COUNT(is_lbw)',
        'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)',
        'n_factor_eligible': 'COUNT_IF(factor_eligible)',
        'n_factor_ineligible': 'COUNT_IF(NOT factor_eligible)',
        'n_factor_valid': "COUNT_IF(factor_status = 'valid')",
        'n_factor_imputed': "COUNT_IF(factor_status = 'imputed')",
        'n_factor_unknown': "COUNT_IF(factor_status = 'unknown')",
        'n_factor_not_reported': "COUNT_IF(factor_status = 'not_reported')",
        'n_factor_not_applicable': "COUNT_IF(factor_status = 'not_applicable')",
        'n_factor_invalid': "COUNT_IF(factor_status = 'invalid')",
        'n_factor_not_in_layout': "COUNT_IF(factor_status = 'not_in_layout')",
        'n_retained_ineligible_value': 'COUNT_IF(NOT factor_eligible AND raw_factor_value IS NOT NULL)'
    }) }}
{% endmacro %}

{% macro anthropometry_preflight() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% if var('gold_silver_namespace', '') != 'silver_030'
        or var('extended_maternal_snapshot', 0) != 4795441758377343740
        or var('anthropometry_ref_snapshot', 0) != 4587950446424666102 %}
        {{ exceptions.raise_compiler_error('Anthropometry requires the reviewed Silver 0.3.0 inputs') }}
    {% endif %}
    {% set sql %}
        SELECT variable FROM {{ anthropometry_ref_input() }}
        WHERE variable IN ('bmi_r', 'wtgain_rec')
        GROUP BY variable
        HAVING COUNT_IF(missing_state = 'valid')
                <> CASE variable WHEN 'bmi_r' THEN 6 ELSE 5 END
            OR COUNT_IF(code = '9' AND missing_state = 'unknown') <> 1
            OR MIN(valid_from_year) > 2021 OR MAX(valid_to_year) < 2024
            OR COUNT_IF(verified_against <> 'UG2021') > 0
    {% endset %}
    {% do gold_assert_empty(sql, 'Anthropometry source reference mapping failed') %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT m.record_key FROM {{ extended_maternal_input() }} AS m
            WHERE m.data_year = {{ year }} AND (
                m.silver_contract_version IS DISTINCT FROM '0.3.0'
                OR m.bmi_recode6_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported',
                    'not_applicable', 'invalid', 'not_in_layout')
                OR m.weight_gain_recode5_status NOT IN ('valid', 'imputed', 'unknown',
                    'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
                OR (m.bmi_recode6_status IN ('valid', 'imputed')
                    AND m.bmi_recode6 NOT IN ('1', '2', '3', '4', '5', '6'))
                OR (m.weight_gain_recode5_status IN ('valid', 'imputed')
                    AND m.weight_gain_recode5 NOT IN ('1', '2', '3', '4', '5'))
                OR (m.bmi_recode6_status NOT IN ('valid', 'imputed')
                    AND m.bmi_recode6 IS NOT NULL)
                OR (m.weight_gain_recode5_status NOT IN ('valid', 'imputed')
                    AND m.weight_gain_recode5 IS NOT NULL)
            ) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Anthropometry eligibility/missingness semantics failed: ' ~ year) %}
        {% for bucket in '0123456789ABCDEF' %}
            {% set sql %}
                SELECT COUNT(*) AS joined_rows, COUNT(m.record_key) AS maternal_rows
                FROM {{ mart_input('fact_birth_outcome') }} AS f
                LEFT JOIN {{ extended_maternal_input() }} AS m
                    ON f.data_year = m.data_year AND FROM_HEX(f.record_key) = FROM_HEX(m.record_key)
                WHERE f.data_year = {{ year }} AND m.data_year = {{ year }}
                    AND SUBSTR(f.record_key, 1, 1) = '{{ bucket }}'
                    AND SUBSTR(m.record_key, 1, 1) = '{{ bucket }}'
                HAVING COUNT(*) <> (
                    SELECT COUNT(*) FROM {{ mart_input('fact_birth_outcome') }}
                    WHERE data_year = {{ year }} AND SUBSTR(record_key, 1, 1) = '{{ bucket }}'
                ) OR COUNT(m.record_key) <> COUNT(*)
            {% endset %}
            {% do gold_assert_empty(sql, 'Anthropometry exact join/count mismatch: ' ~ year ~ '/' ~ bucket) %}
        {% endfor %}
    {% endfor %}
{% endmacro %}

{% macro anthropometry_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR silver_maternal_snapshot_id IS DISTINCT FROM {{ var('extended_maternal_snapshot', 0) }}
    OR silver_reference_snapshot_id IS DISTINCT FROM {{ var('anthropometry_ref_snapshot', 0) }}
    OR factor_contract_version IS DISTINCT FROM 'anthropometry_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_association'
    OR factor_name NOT IN ('prepregnancy_bmi_recode6', 'pregnancy_weight_gain_recode5')
    OR source_variable NOT IN ('bmi_r', 'wtgain_rec')
    OR factor_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported',
        'not_applicable', 'invalid', 'not_in_layout')
    OR is_factor_eligible IS NULL
    OR (is_factor_eligible AND (category_code IS NULL OR category_order IS NULL
        OR category_label_en IS NULL OR category_label_vi IS NULL
        OR source_valid_from_year IS NULL OR source_valid_to_year IS NULL
        OR source_verified_against IS DISTINCT FROM 'UG2021'
        OR factor_status NOT IN ('valid', 'imputed')))
    OR (NOT is_factor_eligible AND (category_code IS NOT NULL OR category_order IS NOT NULL
        OR category_label_en IS NOT NULL OR category_label_vi IS NOT NULL
        OR source_valid_from_year IS NOT NULL OR source_valid_to_year IS NOT NULL
        OR source_verified_against IS NOT NULL))
    OR (factor_name = 'prepregnancy_bmi_recode6'
        AND (factor_semantics <> 'source_defined_prepregnancy_bmi'
            OR (is_factor_eligible AND category_code NOT IN ('1', '2', '3', '4', '5', '6'))))
    OR (factor_name = 'pregnancy_weight_gain_recode5'
        AND (factor_semantics <> 'source_defined_absolute_pregnancy_weight_gain'
            OR (is_factor_eligible AND category_code NOT IN ('1', '2', '3', '4', '5'))))
    OR n_factor_eligible + n_factor_ineligible <> n_births
    OR n_factor_valid + n_factor_imputed <> n_factor_eligible
    OR n_factor_valid + n_factor_imputed + n_factor_unknown + n_factor_not_reported
        + n_factor_not_applicable + n_factor_invalid + n_factor_not_in_layout <> n_births
    OR n_retained_ineligible_value <> 0
    OR n_factor_scope_eligible + n_factor_scope_ineligible <> n_factor_scope_births
    OR factor_eligible_pct IS DISTINCT FROM
        (CAST(n_factor_scope_eligible AS DOUBLE) * 100 / NULLIF(n_factor_scope_births, 0))
    OR factor_missing_pct IS DISTINCT FROM
        (CAST(n_factor_scope_ineligible AS DOUBLE) * 100 / NULLIF(n_factor_scope_births, 0))
    OR stratum_pct_of_cohort IS DISTINCT FROM
        (CAST(n_births AS DOUBLE) * 100 / NULLIF(n_factor_scope_births, 0))
    {% for name in anthropometry_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test anthropometry_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ anthropometry_violation_predicate() }}
{% endtest %}

{% macro anthropometry_acceptance() %}
    {% do anthropometry_preflight() %}
    {% set model = ref('mart_maternal_anthropometry_outcome') %}
    {% set partial = ref('int_maternal_anthropometry_partial') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ anthropometry_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Anthropometry invariant failed') %}
    {% for year in var('mart_years') %}
        {% for bucket in '0123456789ABCDEF' %}
            {% set sql %}
                WITH expected AS (
                    SELECT f.data_year, '{{ bucket }}' AS key_bucket, c.cohort_id,
                        x.factor_name, x.source_variable, x.factor_semantics,
                        CASE WHEN x.factor_eligible
                            THEN 'eligible:' || x.factor_status || ':' || x.raw_factor_value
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
                    WHERE f.data_year = {{ year }} AND m.data_year = {{ year }}
                        AND SUBSTR(f.record_key, 1, 1) = '{{ bucket }}'
                        AND SUBSTR(m.record_key, 1, 1) = '{{ bucket }}' AND CASE c.cohort_id
                        {% for cohort in mart_cohorts() %}
                            WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}
                        {% endfor %}
                    END GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
                ), actual AS (
                    SELECT * FROM {{ partial }}
                    WHERE data_year = {{ year }} AND key_bucket = '{{ bucket }}'
                )
                SELECT COALESCE(a.factor_name, e.factor_name)
                FROM actual AS a FULL OUTER JOIN expected AS e
                    ON a.data_year = e.data_year AND a.key_bucket = e.key_bucket
                    AND a.cohort_id = e.cohort_id AND a.factor_name = e.factor_name
                    AND a.stratum_key = e.stratum_key
                WHERE a.factor_name IS NULL OR e.factor_name IS NULL
                    OR a.source_variable IS DISTINCT FROM e.source_variable
                    OR a.factor_semantics IS DISTINCT FROM e.factor_semantics
                    OR a.category_code IS DISTINCT FROM e.category_code
                    OR a.factor_status IS DISTINCT FROM e.factor_status
                    OR a.is_factor_eligible IS DISTINCT FROM e.is_factor_eligible
                    {% for name in anthropometry_counts() %}
                    OR a.{{ name }} IS DISTINCT FROM e.{{ name }}
                    {% endfor %}
                LIMIT 1
            {% endset %}
            {% do gold_assert_empty(sql, 'Anthropometry partial reconciliation failed: ' ~ year ~ '/' ~ bucket) %}
        {% endfor %}
        {% set sql %}
            WITH expected AS (
                SELECT data_year, cohort_id, factor_name, stratum_key,
                    {% for name in anthropometry_counts() %}
                    SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}
                    {% endfor %}
                FROM {{ partial }} WHERE data_year = {{ year }} GROUP BY 1, 2, 3, 4
            ), actual AS (
                SELECT * FROM {{ model }} WHERE data_year = {{ year }}
            )
            SELECT COALESCE(a.factor_name, e.factor_name)
            FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.cohort_id = e.cohort_id
                AND a.factor_name = e.factor_name AND a.stratum_key = e.stratum_key
            WHERE a.factor_name IS NULL OR e.factor_name IS NULL
                {% for name in anthropometry_counts() %}
                OR a.{{ name }} IS DISTINCT FROM e.{{ name }}
                {% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Anthropometry final roll-up mismatch: ' ~ year) %}
    {% endfor %}
    {{ log('Anthropometry acceptance passed; source-defined, descriptive and unpublished', info=true) }}
{% endmacro %}
