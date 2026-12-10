{{ config(enabled=var('gold_enabled', false), materialized='gold_candidate', schema=var('gold_candidate_schema', 'gold_test_unconfigured')) }}

SELECT DISTINCT
    CAST('{{ var("gold_publication_id", "") }}' AS VARCHAR) AS publication_id,
    b.birth_year * 100 + b.birth_month AS birth_month_key,
    b.birth_year,
    b.birth_month,
    CAST(FLOOR((b.birth_month - 1) / 3.0) + 1 AS INTEGER) AS birth_quarter
FROM {{ gold_input('birth_event') }} AS b
WHERE b.data_year IN ({{ var('data_years', [2021]) | join(', ') }})
