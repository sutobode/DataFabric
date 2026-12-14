{% macro infant_factor_rows(alias) %}
    CROSS JOIN UNNEST(ARRAY[
        ROW('infant_sex', 'categorical', 'sex', CAST({{ alias }}.infant_sex AS VARCHAR),
            {{ alias }}.infant_sex_status,
            {{ alias }}.infant_sex_status IN ('valid', 'imputed') AND {{ alias }}.infant_sex IS NOT NULL),
        ROW('plurality', 'categorical', 'dplural', CAST({{ alias }}.plurality AS VARCHAR),
            {{ alias }}.plurality_status,
            {{ alias }}.plurality_status IN ('valid', 'imputed') AND {{ alias }}.plurality IS NOT NULL)
    ]) AS x(factor_name, factor_type, source_variable, raw_factor_value, factor_status, factor_eligible)
{% endmacro %}

{% macro infant_violation_predicate() %}
    {{ mart_common_violation_predicate() }}
    OR factor_name NOT IN ('infant_sex', 'plurality')
    OR factor_contract_version IS DISTINCT FROM 'infant_descriptive_0.1.0'
    OR analysis_kind IS DISTINCT FROM 'descriptive_association'
    OR factor_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
    OR is_factor_eligible IS NULL
    OR (is_factor_eligible AND (factor_value IS NULL OR factor_status NOT IN ('valid', 'imputed')))
    OR (NOT is_factor_eligible AND factor_value IS NOT NULL)
    OR n_factor_eligible + n_factor_ineligible <> n_births
    OR n_factor_imputed > n_factor_eligible
    OR n_retained_ineligible_value > n_factor_ineligible
    {% for name in extended_counts() %}OR {{ name }} < 0 {% endfor %}
{% endmacro %}

{% test infant_invariants(model) %}
    SELECT * FROM {{ model }} WHERE {{ infant_violation_predicate() }}
{% endtest %}

{% macro infant_acceptance() %}
    {% do mart_preflight() %}
    {% set model = ref('mart_infant_factor_outcome') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ infant_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Infant factor invariant failed') %}
    {% for year in var('mart_years') %}
        {% set sql %}
            WITH expected AS (
                SELECT f.data_year, c.cohort_id, x.factor_name, x.factor_type, x.source_variable,
                    CASE WHEN x.factor_eligible THEN 'eligible:' || x.factor_status || ':' || x.raw_factor_value
                        ELSE 'status:' || x.factor_status END AS stratum_key,
                    CASE WHEN x.factor_eligible THEN x.raw_factor_value END AS factor_value,
                    x.factor_status, x.factor_eligible AS is_factor_eligible,
                    {% for name, expression in extended_counts().items() %}{{ expression }} AS {{ name }}{{ ',' if not loop.last }}{% endfor %}
                FROM {{ mart_input('fact_birth_outcome') }} AS f
                {{ infant_factor_rows('f') }}
                CROSS JOIN {{ mart_cohort_rows() }} AS c(cohort_id)
                WHERE f.data_year = {{ year }} AND f.publication_id = '{{ var("foundation_publication_id") }}'
                    AND CASE c.cohort_id
                        {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
                    END
                GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
            ), actual AS (
                SELECT * FROM {{ model }} WHERE data_year = {{ year }}
            )
            SELECT COALESCE(a.factor_name, e.factor_name) FROM actual AS a FULL OUTER JOIN expected AS e
                ON a.data_year = e.data_year AND a.cohort_id = e.cohort_id
                AND a.factor_name = e.factor_name AND a.stratum_key = e.stratum_key
            WHERE a.factor_name IS NULL OR e.factor_name IS NULL
                OR a.factor_type IS DISTINCT FROM e.factor_type
                OR a.source_variable IS DISTINCT FROM e.source_variable
                OR a.factor_value IS DISTINCT FROM e.factor_value
                OR a.factor_status IS DISTINCT FROM e.factor_status
                OR a.is_factor_eligible IS DISTINCT FROM e.is_factor_eligible
                {% for name in extended_counts() %} OR a.{{ name }} IS DISTINCT FROM e.{{ name }}{% endfor %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Infant factor exact reconciliation failed: ' ~ year) %}
    {% endfor %}
    {{ log('Infant factor acceptance passed; descriptive and unpublished', info=true) }}
{% endmacro %}
