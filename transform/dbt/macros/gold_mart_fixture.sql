{% macro mart_fixture(name) %}
    WITH years AS (
        SELECT * FROM (VALUES (2021), (2022), (2023), (2024)) AS y(data_year)
    ), f AS (
        SELECT CAST('{{ var("foundation_publication_id") }}' AS VARCHAR) AS publication_id,
            y.data_year, y.data_year * 100 + t.month AS birth_month_key, t.*,
            CASE row_id WHEN 1 THEN 12 WHEN 2 THEN 50 WHEN 3 THEN 30
                WHEN 5 THEN 30 WHEN 6 THEN 40 WHEN 7 THEN 30 END AS mother_age_years,
            CASE row_id WHEN 3 THEN 'not_reported' WHEN 4 THEN 'unknown' WHEN 5 THEN 'imputed'
                WHEN 8 THEN 'invalid' WHEN 9 THEN 'not_in_layout' WHEN 10 THEN 'not_applicable'
                ELSE 'valid' END AS mother_age_status
        FROM years AS y CROSS JOIN (VALUES
            (1, 1, TRUE, TRUE, TRUE, TRUE, TRUE, '6', 'valid', TRUE),
            (2, 1, FALSE, FALSE, TRUE, FALSE, TRUE, '6', 'valid', TRUE),
            (3, 1, NULL, FALSE, TRUE, TRUE, FALSE, '6', 'not_reported', FALSE),
            (4, 2, FALSE, NULL, TRUE, TRUE, NULL, NULL, 'unknown', FALSE),
            (5, 2, NULL, NULL, TRUE, NULL, TRUE, '3', 'imputed', TRUE),
            (6, 1, TRUE, TRUE, FALSE, TRUE, TRUE, '3', 'valid', TRUE),
            (7, 2, FALSE, FALSE, TRUE, TRUE, TRUE, '6', 'valid', TRUE)
            {% if var('mart_set', 'core') == 'maternal' %}
                , (8, 1, NULL, NULL, FALSE, FALSE, FALSE, NULL, 'invalid', FALSE)
                , (9, 1, NULL, NULL, FALSE, FALSE, FALSE, NULL, 'not_in_layout', FALSE)
                , (10, 1, NULL, NULL, FALSE, FALSE, FALSE, NULL, 'not_applicable', FALSE)
            {% endif %}
        ) AS t(row_id, month, is_preterm, is_lbw, in_us_total, in_cohort_resident, is_singleton,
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
