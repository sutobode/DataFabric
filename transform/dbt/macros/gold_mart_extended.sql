{% macro extended_factor_definitions() %}
    {{ return([
        {'name': 'mother_age_group9', 'value': 'mother_age_group9', 'status': 'mother_age_status', 'type': 'categorical', 'source': 'mager9'},
        {'name': 'mother_race6', 'value': 'mother_race6', 'status': 'mother_race_status', 'type': 'categorical', 'source': 'mrace6'},
        {'name': 'mother_hispanic', 'value': 'mother_hispanic', 'status': 'mother_hispanic_status', 'type': 'categorical', 'source': 'mhisp_r'},
        {'name': 'mother_race_hispanic', 'value': 'mother_race_hispanic', 'status': 'mother_race_hispanic_status', 'type': 'categorical', 'source': 'mracehisp'},
        {'name': 'marital_status', 'value': 'marital_status', 'status': 'marital_status_status', 'type': 'categorical', 'source': 'dmar'},
        {'name': 'payment_source', 'value': 'payment_source', 'status': 'payment_source_status', 'type': 'categorical', 'source': 'pay_rec'},
        {'name': 'prenatal_care_start_month', 'value': 'prenatal_care_start_month', 'status': 'prenatal_care_start_month_status', 'type': 'ordinal_integer', 'source': 'precare'},
        {'name': 'prenatal_visits', 'value': 'prenatal_visits', 'status': 'prenatal_visits_status', 'type': 'integer', 'source': 'previs'},
        {'name': 'prepregnancy_diabetes', 'value': 'prepregnancy_diabetes', 'status': 'prepregnancy_diabetes_status', 'type': 'boolean', 'source': 'rf_pdiab'},
        {'name': 'gestational_diabetes', 'value': 'gestational_diabetes', 'status': 'gestational_diabetes_status', 'type': 'boolean', 'source': 'rf_gdiab'},
        {'name': 'prepregnancy_hypertension', 'value': 'prepregnancy_hypertension', 'status': 'prepregnancy_hypertension_status', 'type': 'boolean', 'source': 'rf_phype'},
        {'name': 'gestational_hypertension', 'value': 'gestational_hypertension', 'status': 'gestational_hypertension_status', 'type': 'boolean', 'source': 'rf_ghype'},
        {'name': 'eclampsia', 'value': 'eclampsia', 'status': 'eclampsia_status', 'type': 'boolean', 'source': 'rf_ehype'},
        {'name': 'prior_preterm_birth', 'value': 'prior_preterm_birth', 'status': 'prior_preterm_birth_status', 'type': 'boolean', 'source': 'rf_ppterm'},
        {'name': 'infertility_treatment', 'value': 'infertility_treatment', 'status': 'infertility_treatment_status', 'type': 'boolean', 'source': 'rf_inftr'},
        {'name': 'fertility_drugs', 'value': 'fertility_drugs', 'status': 'fertility_drugs_status', 'type': 'boolean', 'source': 'rf_fedrg'},
        {'name': 'assisted_reproduction', 'value': 'assisted_reproduction', 'status': 'assisted_reproduction_status', 'type': 'boolean', 'source': 'rf_artec'},
        {'name': 'prior_cesarean', 'value': 'prior_cesarean', 'status': 'prior_cesarean_status', 'type': 'boolean', 'source': 'rf_cesar'},
        {'name': 'smoked_during_pregnancy', 'value': 'smoked_during_pregnancy', 'status': 'smoked_during_pregnancy_status', 'type': 'boolean', 'source': 'cig_rec'},
        {'name': 'wic', 'value': 'wic', 'status': 'wic_status', 'type': 'boolean', 'source': 'wic'}
    ]) }}
{% endmacro %}

{% macro extended_maternal_input() %}
    {% set relation = source('gold_silver', 'maternal_factor') %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% set snapshot = var('extended_maternal_snapshot', '') | string %}
    {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
        {{ exceptions.raise_compiler_error('Explicit Silver maternal snapshot required') }}
    {% endif %}
    {{ relation }} FOR VERSION AS OF {{ snapshot }}
{% endmacro %}

{% macro extended_factor_rows(alias) %}
    CROSS JOIN UNNEST(ARRAY[
        {% for factor in extended_factor_definitions() %}
        ROW('{{ factor.name }}', '{{ factor.type }}', '{{ factor.source }}',
            CAST({{ alias }}.{{ factor.value }} AS VARCHAR), {{ alias }}.{{ factor.status }},
            {{ alias }}.{{ factor.status }} IN ('valid', 'imputed')
                AND {{ alias }}.{{ factor.value }} IS NOT NULL){{ ',' if not loop.last }}
        {% endfor %}
    ]) AS x(factor_name, factor_type, source_variable, raw_factor_value, factor_status, factor_eligible)
{% endmacro %}

{% macro extended_counts() %}
    {{ return({
        'n_births': 'COUNT(*)', 'n_preterm': 'COUNT_IF(is_preterm)',
        'n_known_ga': 'COUNT(is_preterm)', 'n_missing_ga': 'COUNT(*) - COUNT(is_preterm)',
        'n_lbw': 'COUNT_IF(is_lbw)', 'n_known_bw': 'COUNT(is_lbw)',
        'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)',
        'n_factor_eligible': 'COUNT_IF(factor_eligible)',
        'n_factor_ineligible': 'COUNT_IF(NOT factor_eligible)',
        'n_factor_imputed': "COUNT_IF(factor_status = 'imputed')",
        'n_factor_unknown': "COUNT_IF(factor_status = 'unknown')",
        'n_factor_not_reported': "COUNT_IF(factor_status = 'not_reported')",
        'n_factor_not_applicable': "COUNT_IF(factor_status = 'not_applicable')",
        'n_retained_ineligible_value': 'COUNT_IF(NOT factor_eligible AND raw_factor_value IS NOT NULL)'
    }) }}
{% endmacro %}

{% macro extended_preflight() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set expected = {2021: 3693386, 2022: 3699040, 2023: 3627522, 2024: 3661098} %}
    {% for year in var('mart_years') %}
    {% if var('gold_silver_namespace', 'silver') == 'silver_030' %}
        {% set sql %}
            SELECT m.record_key FROM {{ extended_maternal_input() }} AS m
            WHERE m.data_year = {{ year }} AND (
                m.silver_contract_version IS DISTINCT FROM '0.3.0'
                {% for factor in extended_factor_definitions() %}
                OR (m.{{ factor.status }} IN ('valid', 'imputed') AND m.{{ factor.value }} IS NULL)
                OR (m.{{ factor.status }} NOT IN ('valid', 'imputed') AND m.{{ factor.value }} IS NOT NULL)
                {% endfor %}
            ) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Silver 0.3.0 corrected missing-value semantics failed') %}
    {% endif %}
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
        {% do gold_assert_empty(sql, 'Extended factor exact join/count mismatch: ' ~ year ~ '/' ~ bucket) %}
    {% endfor %}
    {% endfor %}
{% endmacro %}

{% materialization gold_extended_partial, adapter='trino' %}
    {% do mart_validate() %}
    {% if this.schema != var('mart_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only isolated create-only extended partials are allowed') }}
    {% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing mart candidate: ' ~ this) }}
    {% endif %}
    {% if sql.count('__EXTENDED_YEAR__') < 2 or sql.count('__EXTENDED_BUCKET__') < 2 %}
        {{ exceptions.raise_compiler_error('Extended partial requires bounded source predicates') }}
    {% endif %}
    {% do gold_low_memory() %}
    {% for year in var('mart_years') %}
    {% for bucket in '0123456789ABCDEF' %}
        {% call statement('main') %}
            {% if year == var('mart_years')[0] and loop.first %}
                CREATE TABLE {{ this }} WITH (format_version = 2, partitioning = ARRAY['data_year']) AS
            {% else %} INSERT INTO {{ this }} {% endif %}
            {{ sql.replace('__EXTENDED_YEAR__', year | string).replace('__EXTENDED_BUCKET__', bucket) }}
        {% endcall %}
    {% endfor %}
    {% endfor %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}

{% macro extended_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR factor_contract_version IS DISTINCT FROM 'extended_factor_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_association'
    OR factor_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
    OR is_factor_eligible IS NULL
    OR (is_factor_eligible AND (factor_value IS NULL OR factor_status NOT IN ('valid', 'imputed')))
    OR (NOT is_factor_eligible AND factor_value IS NOT NULL)
    OR n_factor_eligible + n_factor_ineligible <> n_births
    OR n_factor_imputed + n_factor_unknown + n_factor_not_reported + n_factor_not_applicable > n_factor_ineligible + n_factor_eligible
    OR n_factor_imputed > n_factor_eligible
    OR n_retained_ineligible_value > n_factor_ineligible
    {% for name in extended_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test extended_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ extended_violation_predicate() }}
{% endtest %}

{% macro extended_acceptance() %}
    {% do extended_preflight() %}
    {% set model = ref('mart_extended_factor_outcome') %}
    {% set partial = ref('int_extended_factor_partial') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ extended_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Extended factor invariant failed') %}
    {% for year in var('mart_years') %}
    {% for bucket in '0123456789ABCDEF' %}
        {% set sql %}
            WITH expected AS (
                SELECT f.data_year, '{{ bucket }}' AS key_bucket, c.cohort_id, x.factor_name,
                    x.factor_type, x.source_variable,
                    CASE WHEN x.factor_eligible THEN 'eligible:' || x.factor_status || ':' || x.raw_factor_value
                        ELSE 'status:' || x.factor_status END AS stratum_key,
                    CASE WHEN x.factor_eligible THEN x.raw_factor_value END AS factor_value,
                    x.factor_status, x.factor_eligible AS is_factor_eligible,
                    {% for name, expression in extended_counts().items() %}{{ expression }} AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                FROM {{ mart_input('fact_birth_outcome') }} AS f
                INNER JOIN {{ extended_maternal_input() }} AS m
                    ON f.data_year = m.data_year AND FROM_HEX(f.record_key) = FROM_HEX(m.record_key)
                {{ extended_factor_rows('m') }}
                CROSS JOIN {{ mart_cohort_rows() }} AS c(cohort_id)
                WHERE f.data_year = {{ year }} AND m.data_year = {{ year }}
                    AND SUBSTR(f.record_key, 1, 1) = '{{ bucket }}'
                    AND SUBSTR(m.record_key, 1, 1) = '{{ bucket }}' AND CASE c.cohort_id
                    {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
                END GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
            ), actual AS (
                SELECT * FROM {{ partial }} WHERE data_year = {{ year }} AND key_bucket = '{{ bucket }}'
            )
            SELECT COALESCE(a.factor_name, e.factor_name) FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.key_bucket = e.key_bucket
                AND a.cohort_id = e.cohort_id AND a.factor_name = e.factor_name
                AND a.stratum_key = e.stratum_key
            WHERE a.factor_name IS NULL OR e.factor_name IS NULL
                OR a.factor_type IS DISTINCT FROM e.factor_type
                OR a.source_variable IS DISTINCT FROM e.source_variable
                OR a.factor_value IS DISTINCT FROM e.factor_value
                OR a.factor_status IS DISTINCT FROM e.factor_status
                OR a.is_factor_eligible IS DISTINCT FROM e.is_factor_eligible
                {% for name in extended_counts() %} OR a.{{ name }} IS DISTINCT FROM e.{{ name }}{% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Extended factor partial reconciliation failed: ' ~ year ~ '/' ~ bucket) %}
    {% endfor %}
        {% set sql %}
            WITH expected AS (
                SELECT data_year, cohort_id, factor_name, stratum_key,
                    {% for name in extended_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                FROM {{ partial }} WHERE data_year = {{ year }} GROUP BY 1, 2, 3, 4
            ), actual AS (
                SELECT * FROM {{ model }} WHERE data_year = {{ year }}
            )
            SELECT a.factor_name FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.cohort_id = e.cohort_id
                AND a.factor_name = e.factor_name AND a.stratum_key = e.stratum_key
            WHERE a.factor_name IS NULL OR e.factor_name IS NULL
                {% for name in extended_counts() %} OR a.{{ name }} IS DISTINCT FROM e.{{ name }}{% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Extended factor final roll-up mismatch: ' ~ year) %}
    {% endfor %}
    {{ log('Extended factor acceptance passed; descriptive and unpublished', info=true) }}
{% endmacro %}
