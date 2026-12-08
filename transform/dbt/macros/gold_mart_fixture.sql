{% macro mart_fixture(name) %}
    WITH years AS (
        SELECT * FROM (VALUES (2021), (2022), (2023), (2024)) AS y(data_year)
    ), f AS (
        SELECT CAST('{{ var("foundation_publication_id") }}' AS VARCHAR) AS publication_id,
            y.data_year, y.data_year * 100 + t.month AS birth_month_key, t.*
        FROM years AS y CROSS JOIN (VALUES
            (1, TRUE, TRUE, TRUE, TRUE, TRUE, '6', 'valid', TRUE),
            (1, FALSE, FALSE, TRUE, FALSE, TRUE, '6', 'valid', TRUE),
            (1, NULL, FALSE, TRUE, TRUE, FALSE, '6', 'not_reported', FALSE),
            (2, FALSE, NULL, TRUE, TRUE, NULL, NULL, 'unknown', FALSE),
            (2, NULL, NULL, TRUE, NULL, TRUE, '3', 'imputed', TRUE),
            (1, TRUE, TRUE, FALSE, TRUE, TRUE, '3', 'valid', TRUE),
            (2, FALSE, FALSE, TRUE, TRUE, TRUE, '6', 'valid', TRUE)
        ) AS t(month, is_preterm, is_lbw, in_us_total, in_cohort_resident, is_singleton,
            mother_education, mother_education_status, is_education_eligible)
    )
    {% if name == 'fact_birth_outcome' %}
        SELECT * FROM f
    {% elif name == 'dim_birth_month' %}
        SELECT '{{ var("foundation_publication_id") }}' AS publication_id,
            data_year AS birth_year, m.birth_month, data_year * 100 + m.birth_month AS birth_month_key
        FROM years CROSS JOIN (VALUES (1), (2), (3)) AS m(birth_month)
    {% else %}
        SELECT DISTINCT publication_id, data_year, mother_education AS education_code,
            mother_education_status AS education_status, is_education_eligible
        FROM f
    {% endif %}
{% endmacro %}
