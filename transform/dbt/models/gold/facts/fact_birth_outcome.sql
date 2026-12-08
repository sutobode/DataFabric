{{ config(enabled=var('gold_enabled', false), materialized='gold_candidate', schema=var('gold_candidate_schema', 'gold_test_unconfigured')) }}
-- depends_on: {{ ref('dim_birth_month') }}
-- depends_on: {{ ref('dim_mother_education') }}

SELECT
    CAST('{{ var("gold_publication_id", "") }}' AS VARCHAR) AS publication_id,
    {% for field in gold_birth_fields() %}
        b.{{ field }},
    {% endfor %}
    b.birth_year * 100 + b.birth_month AS birth_month_key,
    {{ gold_education_key('m') }} AS education_key,
    {% for field in gold_maternal_fields() %}
        m.{{ field }},
    {% endfor %}
    {{ gold_eligible('m') }} AS is_education_eligible,
    b._silver_loaded_at AS birth_silver_loaded_at,
    m._silver_loaded_at AS maternal_silver_loaded_at,
    CAST(from_iso8601_timestamp('{{ var("gold_loaded_at", "2000-01-01T00:00:00Z") }}')
        AS TIMESTAMP(6) WITH TIME ZONE) AS gold_loaded_at
FROM {{ gold_input('birth_event') }} AS b
INNER JOIN {{ gold_input('maternal_factor') }} AS m
    -- Lossless for the uppercase 64-hex domain enforced by preflight. Preserve b.record_key.
    ON b.data_year = m.data_year AND FROM_HEX(b.record_key) = FROM_HEX(m.record_key)
WHERE b.data_year = CAST('__GOLD_DATA_YEAR__' AS INTEGER)
    AND m.data_year = CAST('__GOLD_DATA_YEAR__' AS INTEGER)
    -- Replaced only by the create-only materialization, exhaustively for 0..F.
    AND SUBSTR(b.record_key, 1, 1) = '__GOLD_HEX_BUCKET__'
    AND SUBSTR(m.record_key, 1, 1) = '__GOLD_HEX_BUCKET__'
