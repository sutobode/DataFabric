{% macro tpehg_signal_validate() %}
    {% set expected_snapshots = {
        'signal_record': 2330340160857076772,
        'signal_sample': 2064890195327157217
    } %}
    {% if not modules.re.fullmatch('gold_test_tpehg_signal_030_[0-9]{2}', var('tpehg_signal_schema', ''))
        or not var('tpehg_signal_enabled', false)
        or var('tpehg_signal_silver_namespace', '') != 'silver_030'
        or var('tpehg_signal_package_sha256', '') !=
            '994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850'
        or var('tpehg_signal_snapshots', {}) != expected_snapshots %}
        {{ exceptions.raise_compiler_error('TPEHG Gold requires the reviewed Silver 0.3.0 inputs and a fresh isolated schema') }}
    {% endif %}
{% endmacro %}

{% macro tpehg_signal_input(name) %}
    {% if name not in ['signal_record', 'signal_sample'] %}
        {{ exceptions.raise_compiler_error('Unsupported Silver TPEHG input: ' ~ name) }}
    {% endif %}
    {% set relation = source('silver_tpehg_signal', name) %}
    {% if execute %}
        {% do tpehg_signal_validate() %}
        {% set snapshot = var('tpehg_signal_snapshots', {}).get(name, '') | string %}
        {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
            {{ exceptions.raise_compiler_error('An explicit Silver snapshot is required for ' ~ name) }}
        {% endif %}
        {{ return(relation ~ ' FOR VERSION AS OF ' ~ snapshot) }}
    {% endif %}
    {{ return(relation) }}
{% endmacro %}

{% macro tpehg_signal_channel_key(signal_name) %}
    to_hex(sha256(to_utf8(concat_ws('|', 'physionet_tpehg_stream', {{ signal_name }}))))
{% endmacro %}

{% materialization gold_tpehg_signal_candidate, adapter='trino' %}
    {% do tpehg_signal_validate() %}
    {% if this.schema != var('tpehg_signal_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only fresh, create-only TPEHG candidates are supported') }}
    {% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing to overwrite existing TPEHG candidate: ' ~ this) }}
    {% endif %}
    {% do gold_low_memory() %}
    {% call statement('main') %}
        CREATE TABLE {{ this }} WITH (format_version = 2) AS {{ sql }}
    {% endcall %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}
