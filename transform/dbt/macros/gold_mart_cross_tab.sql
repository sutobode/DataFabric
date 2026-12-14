{% macro cross_tab_age_group(alias) %}
    CASE
        WHEN {{ alias }}.mother_age_years < 20 THEN '<20'
        WHEN {{ alias }}.mother_age_years < 25 THEN '20-24'
        WHEN {{ alias }}.mother_age_years < 30 THEN '25-29'
        WHEN {{ alias }}.mother_age_years < 35 THEN '30-34'
        WHEN {{ alias }}.mother_age_years < 40 THEN '35-39'
        WHEN {{ alias }}.mother_age_years IS NOT NULL THEN '40+'
    END
{% endmacro %}

{% macro cross_tab_pair_rows(fact_alias, maternal_alias) %}
    CROSS JOIN UNNEST(ARRAY[
        ROW('mother_age_group6_x_smoked_during_pregnancy',
            'mother_age_group6', 'categorical', 'mager', CAST({{ cross_tab_age_group(fact_alias) }} AS VARCHAR),
            {{ fact_alias }}.mother_age_status,
            {{ fact_alias }}.mother_age_status IN ('valid', 'imputed')
                AND {{ fact_alias }}.mother_age_years IS NOT NULL,
            'smoked_during_pregnancy', 'boolean', 'cig_rec',
            CAST({{ maternal_alias }}.smoked_during_pregnancy AS VARCHAR),
            {{ maternal_alias }}.smoked_during_pregnancy_status,
            {{ maternal_alias }}.smoked_during_pregnancy_status IN ('valid', 'imputed')
                AND {{ maternal_alias }}.smoked_during_pregnancy IS NOT NULL),
        ROW('mother_age_group6_x_prepregnancy_diabetes',
            'mother_age_group6', 'categorical', 'mager', CAST({{ cross_tab_age_group(fact_alias) }} AS VARCHAR),
            {{ fact_alias }}.mother_age_status,
            {{ fact_alias }}.mother_age_status IN ('valid', 'imputed')
                AND {{ fact_alias }}.mother_age_years IS NOT NULL,
            'prepregnancy_diabetes', 'boolean', 'rf_pdiab',
            CAST({{ maternal_alias }}.prepregnancy_diabetes AS VARCHAR),
            {{ maternal_alias }}.prepregnancy_diabetes_status,
            {{ maternal_alias }}.prepregnancy_diabetes_status IN ('valid', 'imputed')
                AND {{ maternal_alias }}.prepregnancy_diabetes IS NOT NULL),
        ROW('mother_age_group6_x_prior_preterm_birth',
            'mother_age_group6', 'categorical', 'mager', CAST({{ cross_tab_age_group(fact_alias) }} AS VARCHAR),
            {{ fact_alias }}.mother_age_status,
            {{ fact_alias }}.mother_age_status IN ('valid', 'imputed')
                AND {{ fact_alias }}.mother_age_years IS NOT NULL,
            'prior_preterm_birth', 'boolean', 'rf_ppterm',
            CAST({{ maternal_alias }}.prior_preterm_birth AS VARCHAR),
            {{ maternal_alias }}.prior_preterm_birth_status,
            {{ maternal_alias }}.prior_preterm_birth_status IN ('valid', 'imputed')
                AND {{ maternal_alias }}.prior_preterm_birth IS NOT NULL),
        ROW('infant_sex_x_plurality',
            'infant_sex', 'categorical', 'sex', CAST({{ fact_alias }}.infant_sex AS VARCHAR),
            {{ fact_alias }}.infant_sex_status,
            {{ fact_alias }}.infant_sex_status IN ('valid', 'imputed')
                AND {{ fact_alias }}.infant_sex IS NOT NULL,
            'plurality', 'categorical', 'dplural', CAST({{ fact_alias }}.plurality AS VARCHAR),
            {{ fact_alias }}.plurality_status,
            {{ fact_alias }}.plurality_status IN ('valid', 'imputed')
                AND {{ fact_alias }}.plurality IS NOT NULL)
    ]) AS x(
        pair_name,
        left_factor_name, left_factor_type, left_source_variable,
        raw_left_value, left_status, left_eligible,
        right_factor_name, right_factor_type, right_source_variable,
        raw_right_value, right_status, right_eligible
    )
{% endmacro %}

{% macro cross_tab_counts() %}
    {{ return({
        'n_births': 'COUNT(*)', 'n_preterm': 'COUNT_IF(is_preterm)',
        'n_known_ga': 'COUNT(is_preterm)', 'n_missing_ga': 'COUNT(*) - COUNT(is_preterm)',
        'n_lbw': 'COUNT_IF(is_lbw)', 'n_known_bw': 'COUNT(is_lbw)',
        'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)',
        'n_pair_eligible': 'COUNT_IF(left_eligible AND right_eligible)',
        'n_pair_ineligible': 'COUNT_IF(NOT (left_eligible AND right_eligible))',
        'n_left_eligible': 'COUNT_IF(left_eligible)',
        'n_left_ineligible': 'COUNT_IF(NOT left_eligible)',
        'n_left_imputed': "COUNT_IF(left_status = 'imputed')",
        'n_left_unknown': "COUNT_IF(left_status = 'unknown')",
        'n_left_not_reported': "COUNT_IF(left_status = 'not_reported')",
        'n_left_not_applicable': "COUNT_IF(left_status = 'not_applicable')",
        'n_left_retained_ineligible_value': 'COUNT_IF(NOT left_eligible AND raw_left_value IS NOT NULL)',
        'n_right_eligible': 'COUNT_IF(right_eligible)',
        'n_right_ineligible': 'COUNT_IF(NOT right_eligible)',
        'n_right_imputed': "COUNT_IF(right_status = 'imputed')",
        'n_right_unknown': "COUNT_IF(right_status = 'unknown')",
        'n_right_not_reported': "COUNT_IF(right_status = 'not_reported')",
        'n_right_not_applicable': "COUNT_IF(right_status = 'not_applicable')",
        'n_right_retained_ineligible_value': 'COUNT_IF(NOT right_eligible AND raw_right_value IS NOT NULL)'
    }) }}
{% endmacro %}

{% macro cross_tab_dimensions() %}
    {{ return([
        'pair_name',
        'left_factor_name', 'left_factor_type', 'left_source_variable',
        'left_value', 'left_status', 'is_left_eligible',
        'right_factor_name', 'right_factor_type', 'right_source_variable',
        'right_value', 'right_status', 'is_right_eligible', 'stratum_key'
    ]) }}
{% endmacro %}

{% macro cross_tab_preflight() %}
    {# The maternal join is deliberately exact before any pair expansion. #}
    {% do extended_preflight() %}
{% endmacro %}

{% materialization gold_cross_tab_partial, adapter='trino' %}
    {% do mart_validate() %}
    {% if this.schema != var('mart_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only isolated create-only cross-tab partials are allowed') }}
    {% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing mart candidate: ' ~ this) }}
    {% endif %}
    {% if sql.count('__CROSS_TAB_YEAR__') < 2 or sql.count('__CROSS_TAB_BUCKET__') < 2 %}
        {{ exceptions.raise_compiler_error('Cross-tab partial requires bounded source predicates') }}
    {% endif %}
    {% do gold_low_memory() %}
    {% for year in var('mart_years') %}
    {% for bucket in '0123456789ABCDEF' %}
        {% call statement('main') %}
            {% if year == var('mart_years')[0] and loop.first %}
                CREATE TABLE {{ this }} WITH (format_version = 2, partitioning = ARRAY['data_year']) AS
            {% else %} INSERT INTO {{ this }} {% endif %}
            {{ sql.replace('__CROSS_TAB_YEAR__', year | string).replace('__CROSS_TAB_BUCKET__', bucket) }}
        {% endcall %}
    {% endfor %}
    {% endfor %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}

{% macro cross_tab_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR silver_maternal_snapshot_id IS DISTINCT FROM {{ var('extended_maternal_snapshot', 0) }}
    OR pair_contract_version IS DISTINCT FROM 'cross_tab_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_association'
    OR pair_name NOT IN (
        'mother_age_group6_x_smoked_during_pregnancy',
        'mother_age_group6_x_prepregnancy_diabetes',
        'mother_age_group6_x_prior_preterm_birth',
        'infant_sex_x_plurality'
    )
    OR left_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
    OR right_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
    OR is_left_eligible IS NULL OR is_right_eligible IS NULL
    OR (is_left_eligible AND (left_value IS NULL OR left_status NOT IN ('valid', 'imputed')))
    OR (NOT is_left_eligible AND left_value IS NOT NULL)
    OR (is_right_eligible AND (right_value IS NULL OR right_status NOT IN ('valid', 'imputed')))
    OR (NOT is_right_eligible AND right_value IS NOT NULL)
    OR (left_factor_name = 'mother_age_group6' AND is_left_eligible
        AND left_value NOT IN ('<20', '20-24', '25-29', '30-34', '35-39', '40+'))
    OR n_pair_eligible + n_pair_ineligible <> n_births
    OR n_left_eligible + n_left_ineligible <> n_births
    OR n_right_eligible + n_right_ineligible <> n_births
    OR n_left_imputed > n_left_eligible OR n_right_imputed > n_right_eligible
    OR n_left_retained_ineligible_value > n_left_ineligible
    OR n_right_retained_ineligible_value > n_right_ineligible
    {% for name in cross_tab_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test cross_tab_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ cross_tab_violation_predicate() }}
{% endtest %}

{% macro cross_tab_acceptance() %}
    {% do cross_tab_preflight() %}
    {% set model = ref('mart_factor_cross_tab') %}
    {% set partial = ref('int_cross_tab_partial') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ cross_tab_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Cross-tab invariant failed') %}
    {% for year in var('mart_years') %}
    {% for bucket in '0123456789ABCDEF' %}
        {% set sql %}
            WITH expected AS (
                SELECT f.data_year, '{{ bucket }}' AS key_bucket, c.cohort_id,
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
                WHERE f.data_year = {{ year }} AND m.data_year = {{ year }}
                    AND SUBSTR(f.record_key, 1, 1) = '{{ bucket }}'
                    AND SUBSTR(m.record_key, 1, 1) = '{{ bucket }}'
                    AND f.publication_id = '{{ var("foundation_publication_id") }}'
                    AND CASE c.cohort_id
                        {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
                    END
                GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17
            ), actual AS (
                SELECT * FROM {{ partial }}
                WHERE data_year = {{ year }} AND key_bucket = '{{ bucket }}'
            )
            SELECT COALESCE(a.pair_name, e.pair_name)
            FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.key_bucket = e.key_bucket
                AND a.cohort_id = e.cohort_id AND a.pair_name = e.pair_name
                AND a.stratum_key = e.stratum_key
            WHERE a.pair_name IS NULL OR e.pair_name IS NULL
                {% for name in cross_tab_dimensions() if name not in ['pair_name', 'stratum_key'] %}
                OR a.{{ name }} IS DISTINCT FROM e.{{ name }}
                {% endfor %}
                {% for name in cross_tab_counts() %} OR a.{{ name }} IS DISTINCT FROM e.{{ name }} {% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Cross-tab partial reconciliation failed: ' ~ year ~ '/' ~ bucket) %}
    {% endfor %}
        {% set sql %}
            WITH expected AS (
                SELECT data_year, cohort_id,
                    {% for name in cross_tab_dimensions() %}{{ name }},{% endfor %}
                    {% for name in cross_tab_counts() %}SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                FROM {{ partial }} WHERE data_year = {{ year }}
                GROUP BY 1, 2{% for index in range(3, 17) %}, {{ index }}{% endfor %}
            ), actual AS (
                SELECT * FROM {{ model }} WHERE data_year = {{ year }}
            )
            SELECT COALESCE(a.pair_name, e.pair_name)
            FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.cohort_id = e.cohort_id
                AND a.pair_name = e.pair_name AND a.stratum_key = e.stratum_key
            WHERE a.pair_name IS NULL OR e.pair_name IS NULL
                {% for name in cross_tab_dimensions() if name not in ['pair_name', 'stratum_key'] %}
                OR a.{{ name }} IS DISTINCT FROM e.{{ name }}
                {% endfor %}
                {% for name in cross_tab_counts() %} OR a.{{ name }} IS DISTINCT FROM e.{{ name }} {% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Cross-tab final roll-up mismatch: ' ~ year) %}
    {% endfor %}
    {{ log('Cross-tab acceptance passed; descriptive and unpublished', info=true) }}
{% endmacro %}
