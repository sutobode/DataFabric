{% macro infant_mortality_validate() %}
    {% set expected = {
        'infant_outcome': 4894865713247272759,
        'foundation_fact': 1590019405525355981
    } %}
    {% if not var('infant_mortality_enabled', false)
        or not modules.re.fullmatch('gold_test_infant_mortality_030_[0-9]{2}', var('infant_mortality_schema', ''))
        or var('infant_mortality_silver_namespace', '') != 'silver_030'
        or var('infant_mortality_foundation_schema', '') != 'gold_test_history_2021_2024_030_01'
        or var('infant_mortality_snapshots', {}) != expected %}
        {{ exceptions.raise_compiler_error('Infant mortality Gold requires reviewed Silver 0.3.0 and Foundation inputs') }}
    {% endif %}
{% endmacro %}

{% macro infant_mortality_input(name) %}
    {% do infant_mortality_validate() %}
    {% if name == 'infant_outcome' %}
        {% set relation = source('silver_infant_mortality', 'infant_outcome') %}
    {% elif name == 'foundation_fact' %}
        {% set relation = source('infant_mortality_foundation', 'fact_birth_outcome') %}
    {% else %}
        {{ exceptions.raise_compiler_error('Unsupported infant mortality input: ' ~ name) }}
    {% endif %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% set snapshot = var('infant_mortality_snapshots', {}).get(name, '') | string %}
    {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
        {{ exceptions.raise_compiler_error('Explicit infant mortality snapshot required: ' ~ name) }}
    {% endif %}
    {{ return(relation ~ ' FOR VERSION AS OF ' ~ snapshot) }}
{% endmacro %}

{% macro infant_death_age_key(expression) %}
    to_hex(sha256(to_utf8(concat('death_age_group|', {{ expression }}))))
{% endmacro %}

{% macro infant_cause_key(expression) %}
    to_hex(sha256(to_utf8(concat('infant_cause_recode_130|', {{ expression }}))))
{% endmacro %}

{% macro infant_population_scope(alias) %}
    CASE WHEN {{ alias }}.in_us_total THEN 'US_PERIOD' ELSE 'LINKED_TERRITORIES_PERIOD' END
{% endmacro %}

{% materialization gold_infant_mortality_candidate, adapter='trino' %}
    {% do infant_mortality_validate() %}
    {% if this.schema != var('infant_mortality_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only fresh create-only infant mortality candidates are supported') }}
    {% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing infant mortality candidate: ' ~ this) }}
    {% endif %}
    {% do gold_low_memory() %}
    {% call statement('main') %}
        CREATE TABLE {{ this }} WITH (
            format_version = 2
            {% if model.name in ['fact_infant_death', 'mart_infant_death_trend',
                'mart_infant_death_profile', 'mart_infant_mortality_rate'] %}
                , partitioning = ARRAY['data_year']
            {% endif %}
        ) AS {{ sql }}
    {% endcall %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}
