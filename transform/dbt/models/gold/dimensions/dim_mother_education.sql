{{ config(enabled=var('gold_enabled', false), materialized='gold_candidate', schema=var('gold_candidate_schema', 'gold_test_unconfigured')) }}

WITH categories AS (
    SELECT DISTINCT data_year, mother_education, mother_education_status
    FROM {{ gold_input('maternal_factor') }}
    WHERE data_year IN ({{ var('data_years', [2021]) | join(', ') }})
)

SELECT
    CAST('{{ var("gold_publication_id", "") }}' AS VARCHAR) AS publication_id,
    {{ gold_education_key('m') }} AS education_key,
    m.data_year,
    m.mother_education AS education_code,
    m.mother_education_status AS education_status,
    {{ gold_eligible('m') }} AS is_education_eligible,
    r.label_en,
    r.label_vi
FROM categories AS m
LEFT JOIN {{ gold_input('ref__nchs_code') }} AS r
    ON r.variable = 'meduc' AND r.code = m.mother_education
        AND m.data_year BETWEEN r.valid_from_year AND r.valid_to_year
        AND {{ gold_eligible('m') }}
