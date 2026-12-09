{% macro stat_fields() %}
    {{ return([
        'record_key', 'data_year', 'is_preterm', 'is_lbw', 'gestational_age_status', 'birth_weight_status',
        'ga_method', 'bw_method', 'mother_age_years', 'mother_age_status', 'mother_education',
        'mother_education_status', 'is_education_eligible', 'in_us_total', 'in_cohort_occurrence',
        'in_cohort_resident', 'is_singleton', 'plurality_status', 'quality_flags', 'source_system',
        'source_file_kind', '_source_version', 'silver_contract_version', 'source_row_hash'
    ]) }}
{% endmacro %}

{% macro stat_fixture() %}
    WITH b AS ({{ gold_fixture('birth_event') }}), m AS ({{ gold_fixture('maternal_factor') }})
    SELECT '{{ var("foundation_publication_id") }}' AS publication_id,
        {% for field in stat_fields() %}
            {% if field == 'mother_age_years' %}
                CASE m.mother_education_status WHEN 'unknown' THEN CAST(NULL AS INTEGER)
                    WHEN 'invalid' THEN NULL WHEN 'not_in_layout' THEN NULL WHEN 'not_applicable' THEN NULL
                    ELSE CASE b.record_key WHEN TO_HEX(SHA256(TO_UTF8('a'))) THEN 12
                        WHEN TO_HEX(SHA256(TO_UTF8('b'))) THEN 50 ELSE 30 END END
            {% elif field == 'mother_age_status' %}m.mother_education_status
            {% elif field in ['mother_education', 'mother_education_status'] %}m.{{ field }}
            {% elif field == 'is_education_eligible' %}{{ gold_eligible('m') }}
            {% elif field == 'is_singleton' %}
                CASE WHEN b.record_key = TO_HEX(SHA256(TO_UTF8('j'))) THEN CAST(NULL AS BOOLEAN) ELSE b.is_singleton END
            {% elif field == 'plurality_status' %}
                CASE WHEN b.record_key = TO_HEX(SHA256(TO_UTF8('j'))) THEN 'invalid' ELSE b.plurality_status END
            {% else %}b.{{ field }}{% endif %} AS {{ field }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM b INNER JOIN m ON b.data_year = m.data_year AND b.record_key = m.record_key
{% endmacro %}

{% macro stat_preflight() %}
    {% do mart_preflight() %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT record_key FROM {{ mart_input('fact_birth_outcome') }}
            WHERE data_year = {{ year }} AND (record_key IS NULL OR NOT REGEXP_LIKE(record_key, '^[0-9A-F]{64}$')) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Stat key domain does not support exhaustive batching') %}
    {% endfor %}
{% endmacro %}

{% macro stat_violation_predicate() %}
    publication_id IS DISTINCT FROM '{{ var("mart_publication_id", "") }}'
    OR analysis_contract_version IS DISTINCT FROM 'birth_analysis_0.1.0'
    OR foundation_publication_id IS DISTINCT FROM '{{ var("foundation_publication_id", "") }}'
    OR foundation_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }}
    OR input_kind IS DISTINCT FROM '{{ "fixture" if var("mart_mode", "fixture") == "fixture" else "snapshot" }}'
    OR prediction_ready IS DISTINCT FROM FALSE OR is_safe_for_public_serving IS DISTINCT FROM FALSE
    OR prediction_timing_status IS DISTINCT FROM 'UNVERIFIED_OPEN_M5' OR split_policy_status IS DISTINCT FROM 'OPEN_M5'
    OR data_year NOT IN (2021, 2022, 2023, 2024)
    OR is_preterm_observed IS DISTINCT FROM (is_preterm IS NOT NULL)
    OR is_lbw_observed IS DISTINCT FROM (is_lbw IS NOT NULL)
    OR is_mother_age_eligible IS DISTINCT FROM (mother_age_status IN ('valid', 'imputed') AND mother_age_years IS NOT NULL)
{% endmacro %}

{% test stat_invariants(model) %}SELECT * FROM {{ model }} WHERE {{ stat_violation_predicate() }}{% endtest %}

{% materialization gold_stat_candidate, adapter='trino' %}
    {% do mart_validate() %}
    {% if this.schema != var('mart_schema') or flags.FULL_REFRESH %}{{ exceptions.raise_compiler_error('Isolated create-only statistical product required') }}{% endif %}
    {% if adapter.get_relation(database=this.database, schema=this.schema, identifier=this.identifier) is not none %}
        {{ exceptions.raise_compiler_error('Refusing existing mart candidate: ' ~ this) }}
    {% endif %}
    {% if sql.count('__STAT_YEAR__') != 1 or sql.count('__STAT_PREFIX__') != 1 %}
        {{ exceptions.raise_compiler_error('Bounded statistical projection required') }}
    {% endif %}
    {% do stat_preflight() %}
    {% do gold_low_memory() %}
    {% for year in var('mart_years') %}
    {% for prefix in '0123456789ABCDEF' %}
        {% call statement('main') %}
            {% if year == var('mart_years')[0] and loop.first %}
                CREATE TABLE {{ this }} WITH (format_version = 2, partitioning = ARRAY['publication_id', 'data_year']) AS
            {% else %}INSERT INTO {{ this }}{% endif %}
            {{ sql.replace('__STAT_YEAR__', year | string).replace('__STAT_PREFIX__', prefix) }}
        {% endcall %}
        {% set check_sql %}
            SELECT COUNT(*) FROM {{ this }} WHERE data_year = {{ year }} AND SUBSTR(record_key, 1, 1) = '{{ prefix }}'
            HAVING COUNT(*) <> (SELECT COUNT(*) FROM {{ mart_input('fact_birth_outcome') }}
                WHERE data_year = {{ year }} AND publication_id = '{{ var("foundation_publication_id") }}'
                    AND SUBSTR(record_key, 1, 1) = '{{ prefix }}')
        {% endset %}
        {% do gold_assert_empty(check_sql, 'Stat batch reconciliation failed') %}
        {{ log('Stat batch ' ~ year ~ '/' ~ prefix ~ ' committed and reconciled', info=true) }}
        {% if var('mart_mode') == 'fixture' and var('stat_fixture_interrupt', false) and year == 2024 and prefix == '3' %}
            {{ exceptions.raise_compiler_error('Intentional statistical fixture interruption') }}
        {% endif %}
    {% endfor %}
    {% endfor %}
    {{ return({'relations': [this]}) }}
{% endmaterialization %}

{% macro stat_acceptance() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set model = ref('stat_birth_analysis') %}
    {% set sql %}SELECT record_key FROM {{ model }} WHERE {{ stat_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Mart metadata/rate/serving invariant failed') %}
    {% for year in var('mart_years') %}
        {% for prefix in '0123456789ABCDEF' %}
            {% set sql %}
                WITH keys AS (
                    SELECT record_key, data_year, 1 AS s, 0 AS p FROM {{ mart_input('fact_birth_outcome') }}
                    WHERE data_year = {{ year }} AND publication_id = '{{ var("foundation_publication_id") }}'
                        AND SUBSTR(record_key, 1, 1) = '{{ prefix }}'
                    UNION ALL
                    SELECT record_key, data_year, 0, 1 FROM {{ model }}
                    WHERE data_year = {{ year }} AND SUBSTR(record_key, 1, 1) = '{{ prefix }}'
                ) SELECT record_key FROM keys GROUP BY record_key, data_year
                HAVING SUM(s) <> 1 OR SUM(p) <> 1 LIMIT 1
            {% endset %}
            {% do gold_assert_empty(sql, 'Stat exact key/multiplicity mismatch') %}
            {% set sql %}
                WITH compared AS (
                    SELECT {{ stat_fields() | join(', ') }} FROM {{ mart_input('fact_birth_outcome') }}
                    WHERE data_year = {{ year }} AND publication_id = '{{ var("foundation_publication_id") }}'
                        AND SUBSTR(record_key, 1, 1) = '{{ prefix }}'
                    UNION ALL
                    SELECT {{ stat_fields() | join(', ') }} FROM {{ model }}
                    WHERE data_year = {{ year }} AND SUBSTR(record_key, 1, 1) = '{{ prefix }}'
                ) SELECT record_key FROM compared GROUP BY {{ stat_fields() | join(', ') }} HAVING COUNT(*) <> 2 LIMIT 1
            {% endset %}
            {% do gold_assert_empty(sql, 'Stat exact values/statuses/lineage mismatch') %}
        {% endfor %}
        {% set sql %}
            SELECT COUNT(*) FROM {{ model }} WHERE data_year = {{ year }}
            HAVING COUNT(*) <> {{ 10 if var('mart_mode') == 'fixture' else {2021:3693386,2022:3699040,2023:3627522,2024:3661098}[year] }}
        {% endset %}
        {% do gold_assert_empty(sql, 'Stat year count mismatch') %}
        {{ log('Stat exact acceptance passed: ' ~ year, info=true) }}
    {% endfor %}
    {% for year in var('mart_years') %}
        {% set sql %}
            SELECT record_key FROM {{ model }} WHERE data_year = {{ year }}
                AND (record_key IS NULL OR NOT REGEXP_LIKE(record_key, '^[0-9A-F]{64}$')) LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Unexpected statistical key') %}
    {% endfor %}
    {% if var('mart_mode') == 'fixture' %}
        {% set sql %}
            SELECT data_year FROM {{ model }} GROUP BY data_year HAVING COUNT(*) <> 10
                OR COUNT_IF(is_preterm_observed) <> 7 OR COUNT_IF(is_lbw_observed) <> 7
                OR COUNT_IF(is_mother_age_eligible) <> 5 OR COUNT_IF(is_education_eligible) <> 5
                OR COUNT_IF(mother_age_years IN (12, 50)) <> 2 OR COUNT_IF(is_singleton IS NULL) <> 1
                OR COUNT_IF(mother_education_status = 'not_reported' AND mother_education IS NOT NULL) <> 1
                OR COUNT(DISTINCT source_row_hash) <> 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Stat hand-calculated missingness/boundary/duplicate fixture failed') %}
    {% endif %}
    {{ log('Statistical product accepted for descriptive handoff; prediction and splits remain OPEN_M5', info=true) }}
{% endmacro %}
