{% macro mart_validate() %}
    {% for name in ['mart_schema', 'foundation_schema', 'mart_publication_id', 'foundation_publication_id'] %}
        {% if not modules.re.fullmatch('gold_test_[a-z0-9_]+', var(name, '')) %}
            {{ exceptions.raise_compiler_error('Invalid isolated mart parameter: ' ~ name) }}
        {% endif %}
    {% endfor %}
    {% if var('mart_schema') == var('foundation_schema') or var('table_prefix', '') != ''
        or var('mart_mode', '') not in ['fixture', 'foundation'] %}
        {{ exceptions.raise_compiler_error('Marts require distinct source/target and explicit mode') }}
    {% endif %}
    {% if var('mart_years', []) != [2021, 2022, 2023, 2024] %}
        {{ exceptions.raise_compiler_error('Phase 3A requires exactly 2021-2024') }}
    {% endif %}
    {% if var('gold_silver_namespace', 'silver') not in ['silver', 'silver_030'] %}
        {{ exceptions.raise_compiler_error('gold_silver_namespace must be silver or silver_030') }}
    {% endif %}
{% endmacro %}

{% macro mart_input(name) %}
    {% set relation = source('validated_foundation', name) %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% do mart_validate() %}
    {% if var('mart_mode') == 'fixture' %}
        {% if var('mart_set', 'core') == 'statistical' and name == 'fact_birth_outcome' %}
            ({{ stat_fixture() }})
        {% elif var('mart_set', 'core') == 'dq' and name == 'fact_birth_outcome' %}
            ({{ dq_foundation_fixture() }})
        {% else %}({{ mart_fixture(name) }}){% endif %}
    {% else %}
        {% set snapshot = var('foundation_snapshots', {}).get(name, '') | string %}
        {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
            {{ exceptions.raise_compiler_error('Missing Foundation snapshot: ' ~ name) }}
        {% endif %}
        {{ relation }} FOR VERSION AS OF {{ snapshot }}
    {% endif %}
{% endmacro %}

{% macro mart_cohorts() %}
    {{ return(['us_all_exploratory_v1', 'us_resident_exploratory_v1', 'us_singleton_exploratory_v1']) }}
{% endmacro %}

{% macro mart_cohort_rows() %}
    (VALUES {% for cohort in mart_cohorts() %}('{{ cohort }}'){{ ', ' if not loop.last }}{% endfor %})
{% endmacro %}

{% macro mart_filter(alias, cohort) %}
    {{ alias }}.in_us_total
    {% if cohort == 'us_resident_exploratory_v1' %} AND {{ alias }}.in_cohort_resident
    {% elif cohort == 'us_singleton_exploratory_v1' %} AND {{ alias }}.is_singleton
    {% endif %}
{% endmacro %}

{% macro mart_counts() %}
    {{ return({
        'n_births': 'COUNT(*)', 'n_preterm': 'COUNT_IF(is_preterm)', 'n_known_ga': 'COUNT(is_preterm)',
        'n_missing_ga': 'COUNT(*) - COUNT(is_preterm)', 'n_lbw': 'COUNT_IF(is_lbw)',
        'n_known_bw': 'COUNT(is_lbw)', 'n_missing_bw': 'COUNT(*) - COUNT(is_lbw)',
        'n_education_eligible': 'COUNT_IF(is_education_eligible)',
        'n_education_ineligible': 'COUNT_IF(NOT is_education_eligible)',
        'n_education_imputed': "COUNT_IF(is_education_eligible AND mother_education_status = 'imputed')",
        'n_retained_ineligible_code': 'COUNT_IF(NOT is_education_eligible AND mother_education IS NOT NULL)'
    }) }}
{% endmacro %}

{% macro mart_education_key(code, status, eligible) %}
    CASE WHEN {{ eligible }} THEN 'eligible:' || {{ status }} || ':' || {{ code }}
        ELSE 'status:' || {{ status }} END
{% endmacro %}

{% macro mart_metadata() %}
    CAST('{{ var("mart_publication_id", "") }}' AS VARCHAR) AS publication_id,
    CAST('{{ var("foundation_publication_id", "") }}' AS VARCHAR) AS foundation_publication_id,
    CAST({{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }} AS BIGINT) AS foundation_fact_snapshot_id,
    CAST({{ var('foundation_snapshots', {}).get('dim_birth_month', 0) }} AS BIGINT) AS foundation_month_snapshot_id,
    CAST({{ var('foundation_snapshots', {}).get('dim_mother_education', 0) }} AS BIGINT) AS foundation_education_snapshot_id,
    CAST('{{ var("mart_mode", "fixture") }}' AS VARCHAR) AS foundation_input_kind,
    CAST('exploratory_0.1.0' AS VARCHAR) AS kpi_contract_version
{% endmacro %}

{% macro mart_rates_policy() %}
    CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct,
    n_births = 0 AS is_structural_zero,
    CAST('OPEN_M4' AS VARCHAR) AS cohort_approval_status,
    CAST('OPEN_M4_M6' AS VARCHAR) AS suppression_policy_status,
    CAST(NULL AS INTEGER) AS suppression_threshold,
    CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving
{% endmacro %}

{% macro mart_preflight() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set expected = {2021: 3693386, 2022: 3699040, 2023: 3627522, 2024: 3661098} %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT COUNT(*) FROM {{ mart_input('fact_birth_outcome') }}
            WHERE data_year = {{ year }}
            HAVING COUNT(*) <> {{ (10 if var('mart_set', 'core') in ['maternal', 'statistical'] else 7) if var('mart_mode') == 'fixture' else expected[year] }}
                OR COUNT_IF(publication_id IS DISTINCT FROM '{{ var("foundation_publication_id") }}') <> 0
        {% endset %}
        {% do gold_assert_empty(sql, 'Foundation count/publication mismatch') %}
    {% endfor %}
    {% for name in ['dim_birth_month', 'dim_mother_education'] %}
        {% set sql %}
            SELECT publication_id FROM {{ mart_input(name) }}
            WHERE publication_id IS DISTINCT FROM '{{ var("foundation_publication_id") }}' LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Foundation dimension publication mismatch') %}
    {% endfor %}
{% endmacro %}

{% materialization gold_mart_candidate, adapter='trino' %}
    {% do mart_validate() %}
    {% if model.name == 'mart_data_quality' and not modules.re.fullmatch('[0-9T:.+Z-]+', var('dq_measured_at', '')) %}
        {{ exceptions.raise_compiler_error('Explicit DQ measurement timestamp required') }}
    {% endif %}
    {% if this.schema != var('mart_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only isolated create-only marts are allowed') }}
    {% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing mart candidate: ' ~ this) }}
    {% endif %}
    {% if '__MART_YEAR__' not in sql %}{{ exceptions.raise_compiler_error('Year bound required') }}{% endif %}
    {% do gold_low_memory() %}
    {% for year in var('mart_years') %}
        {% call statement('main') %}
            {% if loop.first %}
                CREATE TABLE {{ this }} WITH (format_version = 2, partitioning = ARRAY['data_year']) AS
            {% else %} INSERT INTO {{ this }} {% endif %}
            {{ sql.replace('__MART_YEAR__', year | string) }}
        {% endcall %}
        {{ log(model.name ~ ': committed year ' ~ year, info=true) }}
    {% endfor %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}
