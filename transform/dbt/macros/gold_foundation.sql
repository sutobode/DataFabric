{% macro gold_validate_candidate() %}
    {% set schema = var('gold_candidate_schema', '') %}
    {% set publication = var('gold_publication_id', '') %}
    {% if not modules.re.fullmatch('gold_test_[a-z0-9_]+', schema)
          or not modules.re.fullmatch('[a-z0-9_]+', publication) %}
        {{ exceptions.raise_compiler_error('Gold requires an isolated gold_test_* schema and publication ID') }}
    {% endif %}
    {% if var('data_years', [2021]) != [2021] or var('table_prefix', '') != '' %}
        {{ exceptions.raise_compiler_error('Foundation supports only [2021], without table_prefix') }}
    {% endif %}
    {% if var('gold_input_mode', '') not in ['fixture', 'silver'] %}
        {{ exceptions.raise_compiler_error('gold_input_mode must be fixture or silver') }}
    {% endif %}
    {% if var('gold_input_mode') == 'silver' and var('gold_fixture_fault', '') != '' %}
        {{ exceptions.raise_compiler_error('Fault injection is fixture-only') }}
    {% endif %}
    {% if not modules.re.fullmatch('[0-9T:.+Z-]+', var('gold_loaded_at', '')) %}
        {{ exceptions.raise_compiler_error('gold_loaded_at must be an explicit ISO timestamp') }}
    {% endif %}
    {{ return(schema) }}
{% endmacro %}

{% macro gold_birth_fields() %}
    {{ return([
        'record_key', 'data_year', 'geo_scope', 'territory_code', 'residence_status',
        'in_us_total', 'in_cohort_occurrence', 'in_cohort_resident',
        'gestational_age_weeks', 'gestational_age_status', 'ga_method', 'is_preterm',
        'birth_weight_g', 'birth_weight_status', 'bw_method', 'is_lbw', 'is_vlbw', 'is_elbw',
        'infant_sex', 'infant_sex_status', 'plurality', 'plurality_status', 'is_singleton',
        'quality_flags', 'source_system', 'source_file_kind', '_source_version', '_batch_id',
        'source_row_hash', 'silver_contract_version', '_source_file', '_source_line'
    ]) }}
{% endmacro %}

{% macro gold_maternal_fields() %}
    {{ return(['mother_age_years', 'mother_age_status', 'mother_education', 'mother_education_status']) }}
{% endmacro %}

{% macro gold_education_key(alias) -%}
    CAST({{ alias }}.data_year AS VARCHAR) || ':' || {{ alias }}.mother_education_status
    || ':' || COALESCE({{ alias }}.mother_education, '~')
{%- endmacro %}

{% macro gold_eligible(alias) -%}
    ({{ alias }}.mother_education_status IN ('valid', 'imputed')
     AND {{ alias }}.mother_education IS NOT NULL)
{%- endmacro %}

{% macro gold_input(name) %}
    {% if name not in ['birth_event', 'maternal_factor', 'ref__nchs_code'] %}
        {{ exceptions.raise_compiler_error('Unsupported Gold input') }}
    {% endif %}
    {# Register source lineage even when fixture SQL is substituted. No upstream builds. #}
    {% set relation = source('gold_silver', name) %}
    {% if not execute %}{{ return(relation) }}{% endif %}
    {% do gold_validate_candidate() %}
    {% if var('gold_input_mode') == 'fixture' %}
        ({{ gold_fixture(name) }})
    {% else %}
        {% set snapshot = var('gold_snapshots', {}).get(name, '') | string %}
        {% if not modules.re.fullmatch('[0-9]+', snapshot) %}
            {{ exceptions.raise_compiler_error('A local snapshot ID is required for ' ~ name) }}
        {% endif %}
        {{ relation }} FOR VERSION AS OF {{ snapshot }}
    {% endif %}
{% endmacro %}

{% macro gold_assert_empty(sql, reason) %}
    {% if execute %}
        {% set result = run_query(sql) %}
        {% if result.rows | length > 0 %}
            {{ exceptions.raise_compiler_error(reason ~ ': ' ~ result.rows[0] | string) }}
        {% endif %}
    {% endif %}
{% endmacro %}

{% macro gold_low_memory() %}
    {% if execute %}
        {% for statement in trino_low_memory_session() %}
            {% do run_query(statement) %}
        {% endfor %}
        {% do run_query("SET SESSION join_distribution_type = 'PARTITIONED'") %}
        {% do run_query("SET SESSION join_reordering_strategy = 'NONE'") %}
    {% endif %}
{% endmacro %}

{% macro gold_key_checks(include_fact=false) %}
    {# Full keyspace, exact counts, bounded memory. No hashing-based equality shortcut. #}
    {% set buckets = 16 if var('gold_input_mode') == 'silver' else 1 %}
    {% for bucket in range(buckets) %}
        {% set sql %}
            WITH keys AS (
                SELECT record_key, data_year, 1 AS b, 0 AS m, 0 AS f
                FROM {{ gold_input('birth_event') }} WHERE data_year = 2021
                UNION ALL
                SELECT record_key, data_year, 0, 1, 0
                FROM {{ gold_input('maternal_factor') }} WHERE data_year = 2021
                {% if include_fact %}
                    UNION ALL
                    SELECT record_key, data_year, 0, 0, 1 FROM {{ ref('fact_birth_outcome') }}
                {% endif %}
            )
            SELECT record_key, data_year, SUM(b), SUM(m), SUM(f)
            FROM keys
            WHERE MOD(CRC32(TO_UTF8(COALESCE(record_key, ''))), {{ buckets }}) = {{ bucket }}
            GROUP BY record_key, data_year
            HAVING record_key IS NULL OR data_year <> 2021 OR SUM(b) <> 1 OR SUM(m) <> 1
                {% if include_fact %} OR SUM(f) <> 1 {% endif %}
            LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Exact key/multiplicity failure, bucket ' ~ bucket) %}
    {% endfor %}
{% endmacro %}

{% macro gold_preflight() %}
    {% do gold_validate_candidate() %}
    {% do gold_low_memory() %}
    {% for name in ['birth_event', 'maternal_factor'] %}
        {% set sql %}
            SELECT record_key FROM {{ gold_input(name) }} WHERE data_year = 2021
                AND (record_key IS NULL OR NOT REGEXP_LIKE(record_key, '^[0-9A-F]{64}$')) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Non-canonical record_key; binary join is unsafe') %}
    {% endfor %}
    {% do gold_key_checks() %}
    {% set sql %}
        SELECT COUNT(*) AS n FROM {{ gold_input('birth_event') }} WHERE data_year = 2021
        HAVING COUNT(*) <> {{ 10 if var('gold_input_mode') == 'fixture' else 3693386 }}
    {% endset %}
    {% do gold_assert_empty(sql, '2021 input count mismatch') %}
    {% set buckets = 16 if var('gold_input_mode') == 'silver' else 1 %}
    {% for bucket in range(buckets) %}
    {% set sql %}
        WITH lineage AS (
            {% for name in ['birth_event', 'maternal_factor'] %}
                SELECT record_key, source_system, source_file_kind, _source_version,
                    _batch_id, source_row_hash, silver_contract_version
                FROM {{ gold_input(name) }} WHERE data_year = 2021
                    AND MOD(CRC32(TO_UTF8(record_key)), {{ buckets }}) = {{ bucket }}
                {% if not loop.last %} UNION ALL {% endif %}
            {% endfor %}
        )
        SELECT record_key FROM lineage
        GROUP BY record_key, source_system, source_file_kind, _source_version,
            _batch_id, source_row_hash, silver_contract_version
        HAVING COUNT(*) <> 2 OR source_system IS DISTINCT FROM 'nchs_natality'
            OR NOT COALESCE({{ gold_compatible_version('silver_contract_version') }}, FALSE)
        LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Silver lineage/status/year invariant failed') %}
    {% endfor %}
    {% set sql %}
        SELECT m.record_key FROM {{ gold_input('maternal_factor') }} AS m
        WHERE m.data_year = 2021 AND (
            m.mother_education_status IS NULL
            OR m.mother_education_status NOT IN ('valid', 'imputed', 'unknown', 'not_reported',
                'not_applicable', 'invalid', 'not_in_layout')
            OR (m.mother_education_status IN ('valid', 'imputed') AND m.mother_education IS NULL)
            OR STRPOS(m.mother_education, ':') > 0 OR STRPOS(m.mother_education, '~') > 0
        ) LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Silver lineage/status/year invariant failed') %}
    {% set sql %}
        SELECT record_key FROM {{ gold_input('birth_event') }}
        WHERE data_year = 2021 AND (
            birth_year IS DISTINCT FROM data_year OR birth_month IS NULL
            OR birth_month NOT BETWEEN 1 AND 12
        ) LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Silver year/month invariant failed') %}
    {% set sql %}
        WITH codes AS (
            SELECT DISTINCT data_year, mother_education
            FROM {{ gold_input('maternal_factor') }} AS m
            WHERE data_year = 2021 AND {{ gold_eligible('m') }}
        )
        SELECT c.mother_education FROM codes AS c
        LEFT JOIN {{ gold_input('ref__nchs_code') }} AS r
            ON r.variable = 'meduc' AND r.code = c.mother_education
                AND c.data_year BETWEEN r.valid_from_year AND r.valid_to_year
        GROUP BY c.mother_education
        HAVING COUNT(r.code) <> 1 OR COUNT(r.label_en) <> 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Education label coverage/overlap failed') %}
    {{ log('Gold preflight passed (exact keys, counts, lineage, labels)', info=true) }}
{% endmacro %}

{% macro gold_compatible_version(column) %}
    {# Reviewed local package/snapshot exception, not a general semver range.
       Evidence: docs/gold/silver-compatibility.md. All other gates still run. #}
    {% set reviewed = {
        'birth_event': 8288343443242429313,
        'maternal_factor': 4595227908151560540,
        'ref__nchs_code': 6200340540887172668
    } %}
    {% set legacy_proven = var('gold_package_sha256', '') ==
        '8bbd2e76c3ced67d2d32c5330b4eec83ffa2fb047a064334b59162db456e60cc'
        and var('gold_snapshots', {}) == reviewed %}
    {{ column }} IN ('0.2.1'{% if legacy_proven %}, '0.1.4'{% endif %})
{% endmacro %}

{% materialization gold_candidate, adapter='trino' %}
    {% do gold_validate_candidate() %}
    {% if this.schema != var('gold_candidate_schema') or flags.FULL_REFRESH %}
        {{ exceptions.raise_compiler_error('Only isolated create-only candidates are supported') }}
    {% endif %}
    {% set existing = adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) %}
    {% if existing is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing candidate: ' ~ this) }}
    {% endif %}
    {% if model.name == 'fact_birth_outcome' %}
        {% do gold_preflight() %}
    {% endif %}
    {% do gold_low_memory() %}
    {% if model.name == 'fact_birth_outcome' %}
        {% if sql.count('__GOLD_HEX_BUCKET__') != 2 %}
            {{ exceptions.raise_compiler_error('Fact requires two bounded source predicates') }}
        {% endif %}
        {% for bucket in '0123456789ABCDEF' %}
            {% set batch_sql = sql.replace('__GOLD_HEX_BUCKET__', bucket) %}
            {% call statement('main') %}
                {% if loop.first %}
                    CREATE TABLE {{ this }}
                    WITH (format_version = 2, partitioning = ARRAY['publication_id', 'data_year'])
                    AS {{ batch_sql }}
                {% else %}
                    INSERT INTO {{ this }} {{ batch_sql }}
                {% endif %}
            {% endcall %}
            {% set check_sql %}
                SELECT COUNT(*) FROM {{ this }}
                WHERE SUBSTR(record_key, 1, 1) = '{{ bucket }}'
                HAVING COUNT(*) <> (
                    SELECT COUNT(*) FROM {{ gold_input('birth_event') }}
                    WHERE data_year = 2021 AND SUBSTR(record_key, 1, 1) = '{{ bucket }}'
                )
            {% endset %}
            {% do gold_assert_empty(check_sql, 'Batch row-count mismatch: ' ~ bucket) %}
            {{ log('Gold fact batch ' ~ bucket ~ '/F committed and reconciled', info=true) }}
            {% if var('gold_input_mode') == 'fixture' and var('gold_fixture_stop_after_bucket', '') == bucket %}
                {{ exceptions.raise_compiler_error('Intentional fixture interruption after batch ' ~ bucket) }}
            {% endif %}
        {% endfor %}
    {% else %}
    {% call statement('main') %}
        CREATE TABLE {{ this }}
        WITH (
            format_version = 2,
            partitioning = ARRAY['publication_id'{% if model.name == 'fact_birth_outcome' %}, 'data_year'{% endif %}]
        ) AS {{ sql }}
    {% endcall %}
    {% endif %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}
