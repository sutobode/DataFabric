{% macro country_health_validate() %}
    {% set schema = var('country_health_schema', '') %}
    {% set snapshots = var('country_health_snapshots', {}) %}
    {% set expected_snapshots = {
        'country_indicator': 724860652191518143,
        'ref__country': 3199521288385298021
    } %}
    {% if not modules.re.fullmatch('gold_test_country_health_030_[0-9]{2}', schema)
        or not var('country_health_enabled', false)
        or var('country_health_silver_namespace', '') != 'silver_030'
        or var('country_health_package_sha256', '') !=
            '994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850'
        or snapshots != expected_snapshots %}
        {{ exceptions.raise_compiler_error('Country health Gold requires the reviewed Silver 0.3.0 inputs and a fresh isolated schema') }}
    {% endif %}
{% endmacro %}

{% macro country_health_input(name) %}
    {% if name not in ['country_indicator', 'ref__country'] %}
        {{ exceptions.raise_compiler_error('Unsupported Silver country-health input') }}
    {% endif %}
    {% set relation = source('silver_country_health', name) %}
    {% if not execute %}
        {{ return(relation) }}
    {% endif %}
    {% do country_health_validate() %}
    {% set snapshot = var('country_health_snapshots', {}).get(name, '') | string %}
    {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
        {{ exceptions.raise_compiler_error('A reviewed Silver snapshot is required for ' ~ name) }}
    {% endif %}
    {{ return(relation ~ ' FOR VERSION AS OF ' ~ snapshot) }}
{% endmacro %}

{% materialization gold_country_candidate, adapter='trino' %}
    {% do country_health_validate() %}
    {% if this.schema != var('country_health_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only fresh, isolated country-health candidates are supported') }}
    {% endif %}
    {% set existing = adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) %}
    {% if existing is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing country-health candidate: ' ~ this) }}
    {% endif %}
    {% do gold_low_memory() %}
    {% call statement('main') %}
        CREATE TABLE {{ this }}
        WITH (
            format_version = 2
            {% if model.name in ['fact_country_indicator', 'mart_country_health_trend'] %}
                , partitioning = ARRAY['data_year']
            {% endif %}
        ) AS {{ sql }}
    {% endcall %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}
