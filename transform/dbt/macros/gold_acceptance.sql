{% test gold_unique_key(model, columns) %}
    SELECT {{ columns | join(', ') }} FROM {{ model }}
    GROUP BY {{ columns | join(', ') }} HAVING COUNT(*) <> 1
{% endtest %}

{% test gold_status(model, column_name) %}
    SELECT {{ column_name }} FROM {{ model }}
    WHERE {{ column_name }} NOT IN
        ('valid', 'imputed', 'unknown', 'not_reported', 'not_applicable', 'invalid', 'not_in_layout')
{% endtest %}

{% macro gold_acceptance() %}
    {% do gold_validate_candidate() %}
    {% do gold_low_memory() %}
    {% do gold_key_checks(include_fact=true) %}
    {% set fact = ref('fact_birth_outcome') %}
    {% set sql %}
        SELECT data_year FROM {{ fact }}
        WHERE data_year IS NULL OR data_year NOT IN ({{ var('data_years', [2021]) | join(', ') }}) LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Unexpected fact year') %}
    {% for year in var('data_years', [2021]) %}
        {% set sql %}
            SELECT COUNT(*) FROM {{ fact }} WHERE data_year = {{ year }}
            HAVING COUNT(*) <> {{ gold_expected_rows(year) }}
        {% endset %}
        {% do gold_assert_empty(sql, 'Fact count mismatch: ' ~ year) %}
    {% endfor %}
    {% for year in var('data_years', [2021]) %}
    {% set sql %}
        SELECT f.record_key FROM {{ fact }} AS f
        LEFT JOIN {{ ref('dim_birth_month') }} AS d
            ON f.publication_id = d.publication_id AND f.birth_month_key = d.birth_month_key
        LEFT JOIN {{ ref('dim_mother_education') }} AS e
            ON f.publication_id = e.publication_id AND f.education_key = e.education_key
        WHERE f.data_year = {{ year }} AND (d.birth_month_key IS NULL OR e.education_key IS NULL
            OR d.birth_year <> f.data_year OR e.data_year <> f.data_year
            OR e.education_code IS DISTINCT FROM f.mother_education
            OR e.education_status IS DISTINCT FROM f.mother_education_status
            OR e.is_education_eligible IS DISTINCT FROM f.is_education_eligible
            OR f.is_education_eligible IS DISTINCT FROM {{ gold_eligible('f') }}
            OR (NOT e.is_education_eligible AND (e.label_en IS NOT NULL OR e.label_vi IS NOT NULL))
            OR (e.is_education_eligible AND e.label_en IS NULL)
            OR d.birth_quarter <> CAST(FLOOR((d.birth_month - 1) / 3.0) + 1 AS INTEGER)
            OR f.is_preterm IS DISTINCT FROM (f.gestational_age_weeks < 37)
            OR f.is_lbw IS DISTINCT FROM (f.birth_weight_g < 2500)
            OR f.is_vlbw IS DISTINCT FROM (f.birth_weight_g < 1500)
            OR f.is_elbw IS DISTINCT FROM (f.birth_weight_g < 1000)
            OR (f.gestational_age_status = 'valid') IS DISTINCT FROM (f.gestational_age_weeks IS NOT NULL)
            OR (f.birth_weight_status = 'valid') IS DISTINCT FROM (f.birth_weight_g IS NOT NULL))
        LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Gold FK/eligibility/outcome invariant failed') %}
    {% endfor %}
    {% for name in ['dim_birth_month', 'dim_mother_education', 'fact_birth_outcome'] %}
        {% set sql %}
            SELECT publication_id FROM {{ ref(name) }}
            WHERE publication_id IS DISTINCT FROM '{{ var("gold_publication_id") }}' LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Publication mismatch: ' ~ name) %}
    {% endfor %}
    {% set buckets = 16 if var('gold_input_mode') == 'silver' else 1 %}
    {% for year in var('data_years', [2021]) %}
    {% for bucket in range(buckets) %}
        {% for source_name in ['birth_event', 'maternal_factor'] %}
        {% set fields = gold_birth_fields() if source_name == 'birth_event'
            else ['record_key', 'data_year'] + gold_maternal_fields() %}
        {% set sql %}
            WITH compared AS (
                SELECT {{ fields | join(', ') }},
                    {% if source_name == 'birth_event' %}
                        birth_month_key, birth_silver_loaded_at
                    {% else %}
                        education_key, maternal_silver_loaded_at
                    {% endif %}
                FROM {{ fact }} WHERE data_year = {{ year }}
                    AND MOD(CRC32(TO_UTF8(record_key)), {{ buckets }}) = {{ bucket }}
                UNION ALL
                SELECT {{ fields | join(', ') }},
                    {% if source_name == 'birth_event' %}
                        s.birth_year * 100 + s.birth_month, s._silver_loaded_at
                    {% else %}
                        {{ gold_education_key('s') }}, s._silver_loaded_at
                    {% endif %}
                FROM {{ gold_input(source_name) }} AS s WHERE data_year = {{ year }}
                    AND MOD(CRC32(TO_UTF8(record_key)), {{ buckets }}) = {{ bucket }}
            )
            SELECT *, COUNT(*) FROM compared
            GROUP BY {% for i in range(1, fields | length + 3) %}{{ i }}{{ ', ' if not loop.last }}{% endfor %}
            HAVING COUNT(*) <> 2 LIMIT 1
        {% endset %}
        {% do gold_assert_empty(sql, 'Source-to-fact preservation failure, year ' ~ year ~ ', bucket ' ~ bucket) %}
        {% endfor %}
    {% endfor %}
    {{ log('Exact source preservation passed: ' ~ year, info=true) }}
    {% endfor %}
    {% set sql %}
        SELECT record_key FROM {{ fact }}
        WHERE gold_loaded_at IS DISTINCT FROM CAST(
            from_iso8601_timestamp('{{ var("gold_loaded_at") }}') AS TIMESTAMP(6) WITH TIME ZONE)
        LIMIT 1
    {% endset %}
    {% do gold_assert_empty(sql, 'Publication timestamp mismatch') %}
    {% if var('gold_input_mode') == 'fixture' %}
        {% set sql %}
            SELECT data_year, COUNT(*) FROM {{ fact }} GROUP BY data_year
            HAVING COUNT(*) <> 10 OR COUNT_IF(is_education_eligible) <> 5
                OR COUNT_IF(mother_education_status = 'imputed') <> 1
                OR COUNT_IF(record_key IN (TO_HEX(SHA256(TO_UTF8('a'))), TO_HEX(SHA256(TO_UTF8('b'))))) <> 2
                OR COUNT_IF(record_key = TO_HEX(SHA256(TO_UTF8('d'))) AND mother_education = '6'
                    AND mother_education_status = 'not_reported' AND NOT is_education_eligible) <> 1
                OR COUNT_IF(is_preterm) <> 6 OR COUNT(is_preterm) <> 7
        {% endset %}
        {% do gold_assert_empty(sql, 'Hand-calculated fixture expectations failed') %}
    {% endif %}
    {% do gold_dimension_coverage() %}
    {% set warning = run_query('SELECT count(*) FROM ' ~ fact ~
        " WHERE NOT is_education_eligible AND mother_education IS NOT NULL") %}
    {{ log('OPEN G02: ineligible education with preserved value = ' ~ warning.rows[0][0], info=true) }}
    {% set counts = run_query('SELECT data_year, count(*) FROM ' ~ fact ~ ' GROUP BY data_year') %}
    {{ log('Gold acceptance passed; counts=' ~ counts.rows | string, info=true) }}
{% endmacro %}

{% macro gold_dimension_coverage() %}
    {# Bidirectional exact set equality: no missing OR unexpected year-specific members/labels. #}
    {% set sql %}
        WITH expected AS (
            SELECT DISTINCT '{{ var("gold_publication_id") }}' AS publication_id,
                birth_year * 100 + birth_month AS birth_month_key, birth_year, birth_month,
                CAST(FLOOR((birth_month - 1) / 3.0) + 1 AS INTEGER) AS birth_quarter
            FROM {{ gold_input('birth_event') }}
            WHERE data_year IN ({{ var('data_years', [2021]) | join(', ') }})
        ), actual AS (SELECT * FROM {{ ref('dim_birth_month') }})
        (SELECT * FROM expected EXCEPT SELECT * FROM actual)
        UNION ALL (SELECT * FROM actual EXCEPT SELECT * FROM expected)
    {% endset %}
    {% do gold_assert_empty(sql, 'Month dimension coverage mismatch') %}
    {% set sql %}
        WITH categories AS (
            SELECT DISTINCT data_year, mother_education, mother_education_status
            FROM {{ gold_input('maternal_factor') }}
            WHERE data_year IN ({{ var('data_years', [2021]) | join(', ') }})
        ), expected AS (
            SELECT '{{ var("gold_publication_id") }}' AS publication_id,
                {{ gold_education_key('m') }} AS education_key,
                m.data_year, m.mother_education, m.mother_education_status,
                {{ gold_eligible('m') }} AS is_education_eligible, r.label_en, r.label_vi
            FROM categories AS m LEFT JOIN {{ gold_input('ref__nchs_code') }} AS r
                ON r.variable = 'meduc' AND r.code = m.mother_education
                    AND m.data_year BETWEEN r.valid_from_year AND r.valid_to_year
                    AND {{ gold_eligible('m') }}
        ), actual AS (SELECT * FROM {{ ref('dim_mother_education') }})
        (SELECT * FROM expected EXCEPT SELECT * FROM actual)
        UNION ALL (SELECT * FROM actual EXCEPT SELECT * FROM expected)
    {% endset %}
    {% do gold_assert_empty(sql, 'Education dimension year/label coverage mismatch') %}
{% endmacro %}
