{% macro dq_subjects() %}
    {{ return({
        'gestational_age_weeks': ['gestational_age_status', 'birth_event'],
        'birth_weight_g': ['birth_weight_status', 'birth_event'],
        'infant_sex': ['infant_sex_status', 'birth_event'],
        'plurality': ['plurality_status', 'birth_event'],
        'mother_age_years': ['mother_age_status', 'maternal_factor'],
        'mother_education': ['mother_education_status', 'maternal_factor']
    }) }}
{% endmacro %}

{% macro dq_registry() %}
    {% set r = {'gold.row_count': ['*', 'all', 'records', 'COUNT(*)']} %}
    {% for field in ['gestational_age_weeks', 'birth_weight_g', 'is_preterm', 'is_lbw'] %}
        {% do r.update({'gold.known_pct.' ~ field: [field, 'known', 'percent', 'COUNT_IF(' ~ field ~ ' IS NOT NULL)']}) %}
        {% do r.update({'gold.missing_pct.' ~ field: [field, 'missing', 'percent', 'COUNT_IF(' ~ field ~ ' IS NULL)']}) %}
    {% endfor %}
    {% for variable, definition in dq_subjects().items() %}
        {% for state in ['valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout'] %}
            {% do r.update({'gold.status_pct.' ~ variable ~ '.' ~ state:
                [variable, state, 'percent', "COUNT_IF(" ~ definition[0] ~ " = '" ~ state ~ "')"]}) %}
        {% endfor %}
    {% endfor %}
    {% do r.update({
        'gold.education_eligible_pct': ['mother_education', 'eligible', 'percent', 'COUNT_IF(is_education_eligible)'],
        'gold.education_ineligible_pct': ['mother_education', 'ineligible', 'percent', 'COUNT_IF(NOT is_education_eligible)'],
        'gold.education_retained_ineligible_pct': ['mother_education', 'retained_ineligible', 'percent', 'COUNT_IF(NOT is_education_eligible AND mother_education IS NOT NULL)'],
        'gold.any_quality_flag_pct': ['quality_flags', 'any', 'percent', 'COUNT_IF(CARDINALITY(quality_flags) > 0)']
    }) %}
    {% for flag in var('dq_flags', []) %}
        {% if not modules.re.fullmatch('[a-z][a-z0-9_]*', flag) %}{{ exceptions.raise_compiler_error('Invalid quality flag label') }}{% endif %}
        {% do r.update({'gold.quality_flag_pct.' ~ flag: ['quality_flags', flag, 'percent', "COUNT_IF(CONTAINS(quality_flags, '" ~ flag ~ "'))"]}) %}
    {% endfor %}
    {{ return(r) }}
{% endmacro %}

{% macro dq_scopes() %}{{ return(['whole_foundation'] + mart_cohorts()) }}{% endmacro %}

{% macro dq_silver_input() %}
    {% set relation = source('silver_dq_observations', 'dq_metrics') %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% if var('mart_mode') == 'fixture' %}({{ dq_silver_fixture() }})
    {% else %}
        {% set snapshot = var('silver_dq_snapshot', '') | string %}
        {% if not modules.re.fullmatch('[0-9]+', snapshot) %}{{ exceptions.raise_compiler_error('Silver DQ snapshot required') }}{% endif %}
        {{ relation }} FOR VERSION AS OF {{ snapshot }}
    {% endif %}
{% endmacro %}

{% macro dq_selected(alias) %}
    {{ alias }}.source_system = 'nchs_natality' AND {{ alias }}.stage = 'after_cleaning'
    AND (
        ({{ alias }}.table_name = 'birth_event' AND {{ alias }}.variable = '*' AND {{ alias }}.metric = 'row_count')
        OR ({{ alias }}.metric IN ('unknown_rate', 'not_reported_rate', 'not_applicable_rate', 'imputed_rate', 'invalid_rate') AND (
            {% for variable, definition in dq_subjects().items() %}
                ({{ alias }}.variable = '{{ variable }}' AND {{ alias }}.table_name = '{{ definition[1] }}'){{ ' OR ' if not loop.last }}
            {% endfor %}
        ))
    )
{% endmacro %}

{% macro dq_silver_projection(alias) %}
    CAST('{{ var("mart_publication_id", "") }}' AS VARCHAR) AS publication_id,
    'dq_exploratory_0.1.0' AS metric_contract_version, 'upstream_pipeline' AS metric_family,
    CASE WHEN {{ alias }}.metric = 'row_count' THEN 'silver.row_count.birth_event'
        ELSE 'silver.status_pct.' || {{ alias }}.variable || '.' || REPLACE({{ alias }}.metric, '_rate', '') END AS metric_id,
    {{ alias }}.data_year, 'silver' AS source_layer, {{ alias }}.source_system,
    '{{ "fixture://silver/dq_metrics" if var("mart_mode", "fixture") == "fixture" else "lakehouse." ~ var("gold_silver_namespace", "silver") ~ ".dq_metrics" }}' AS source_relation,
    CAST({{ var('silver_dq_snapshot', 0) }} AS BIGINT) AS source_snapshot_id,
    CAST(NULL AS VARCHAR) AS foundation_publication_id, CAST(NULL AS VARCHAR) AS foundation_contract_version,
    {{ alias }}.silver_contract_version AS upstream_contract_version,
    'whole_source_file' AS scope_kind, 'file:' || {{ alias }}.source_file_kind AS scope_id,
    CAST(NULL AS VARCHAR) AS cohort_id, {{ alias }}.table_name AS subject_table,
    {{ alias }}.variable, CASE WHEN {{ alias }}.metric = 'row_count' THEN 'all'
        ELSE REPLACE({{ alias }}.metric, '_rate', '') END AS category,
    {{ alias }}.stage, {{ alias }}.run_id, {{ alias }}.measured_at, 'upstream_measurement' AS time_basis,
    {{ alias }}.numerator, {{ alias }}.denominator, {{ alias }}.metric_value,
    CASE WHEN {{ alias }}.metric = 'row_count' THEN 'records' ELSE 'percent' END AS unit,
    CASE WHEN {{ alias }}.metric = 'row_count' THEN 'none' ELSE 'source_subject_records' END AS denominator_basis,
    {{ alias }}.status, {{ alias }}.rule_id, {{ alias }}.threshold AS upstream_threshold,
    'NOT_APPLICABLE' AS cohort_approval_status, 'OPEN_M4_M6' AS suppression_policy_status,
    CAST(NULL AS INTEGER) AS suppression_threshold, CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving, '{{ "fixture" if var("mart_mode", "fixture") == "fixture" else "snapshot" }}' AS input_kind
{% endmacro %}

{% macro dq_preflight() %}
    {% do mart_preflight() %}
    {% if not modules.re.fullmatch('[0-9T:.+Z-]+', var('dq_measured_at', '')) %}{{ exceptions.raise_compiler_error('Real Gold measurement timestamp required') }}{% endif %}
    {% set selected %}
        SELECT * FROM {{ dq_silver_input() }} AS d
        WHERE {{ dq_selected('d') }} AND data_year IN (2021, 2022, 2023, 2024)
    {% endset %}
    {% set sql %}
        WITH d AS ({{ selected }}) SELECT run_id FROM d
        GROUP BY run_id, stage, table_name, source_system, source_file_kind, data_year, variable, metric, rule_id
        HAVING COUNT(*) <> 1
    {% endset %}
    {% do gold_assert_empty(sql, 'DQ upstream grain failed') %}
    {% set sql %}
        WITH d AS ({{ selected }}), totals AS (
            SELECT run_id, data_year, source_file_kind, numerator FROM d WHERE metric = 'row_count'
        )
        SELECT d.run_id FROM d LEFT JOIN totals AS t ON d.run_id = t.run_id AND d.data_year = t.data_year
            AND d.source_file_kind = t.source_file_kind
        WHERE d.run_id IS NULL OR d.measured_at IS NULL OR d.numerator IS NULL OR d.numerator < 0
            OR d.source_file_kind NOT IN ('us', 'territories') OR d.rule_id IS NOT NULL
            OR d.silver_contract_version NOT IN
                {% if var('gold_silver_namespace', 'silver') == 'silver_030' %}
                    ('0.1.3', '0.1.4', '0.3.0')
                {% else %}('0.1.3', '0.1.4'){% endif %}
            OR d.silver_contract_version IS NULL
            OR d.status IS NULL OR d.status NOT IN ('pass', 'warn', 'fail', 'info')
            OR (d.metric = 'row_count' AND (d.denominator IS NOT NULL OR d.metric_value IS DISTINCT FROM CAST(d.numerator AS DOUBLE)))
            OR (d.metric <> 'row_count' AND (d.denominator IS NULL OR d.denominator < 0
                OR d.numerator > d.denominator OR d.denominator IS DISTINCT FROM t.numerator
                OR (d.denominator = 0 AND d.metric_value IS NOT NULL)
                OR (d.denominator > 0 AND (d.metric_value IS NULL OR
                    ABS(d.metric_value - CAST(d.numerator AS DOUBLE) * 100 / d.denominator) > 1e-9))))
    {% endset %}
    {% do gold_assert_empty(sql, 'DQ upstream consistency failed') %}
    {% set sql %}
        WITH d AS ({{ selected }}) SELECT run_id FROM d GROUP BY run_id, data_year, source_file_kind
        HAVING COUNT(*) <> 31 OR COUNT(DISTINCT measured_at) <> 1
    {% endset %}
    {% do gold_assert_empty(sql, 'DQ upstream coverage failed') %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT COUNT(*) FROM {{ dq_silver_input() }} AS d WHERE {{ dq_selected('d') }} AND data_year = {{ year }}
            HAVING COUNT(*) = 0
        {% endset %}
        {% do gold_assert_empty(sql, 'DQ upstream year missing') %}
        {% set sql %}
            SELECT data_year FROM {{ mart_input('fact_birth_outcome') }} WHERE data_year = {{ year }} AND (
                quality_flags IS NULL OR ANY_MATCH(quality_flags, x -> x IS NULL)
                OR source_system IS DISTINCT FROM 'nchs_natality'
                {% for variable, definition in dq_subjects().items() %}
                    OR {{ definition[0] }} IS NULL OR {{ definition[0] }} NOT IN
                        ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
                {% endfor %}
            ) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'DQ Gold status/flag domain failed') %}
    {% endfor %}
{% endmacro %}
