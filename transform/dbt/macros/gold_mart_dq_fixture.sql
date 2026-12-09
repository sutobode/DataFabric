{% macro dq_foundation_fixture() %}
    SELECT publication_id, data_year, birth_month_key, is_preterm, is_lbw, in_us_total,
        in_cohort_resident, CASE WHEN data_year = 2024 THEN FALSE ELSE is_singleton END AS is_singleton,
        mother_education, mother_education_status, is_education_eligible, mother_age_status,
        CASE WHEN is_preterm IS NULL THEN CAST(NULL AS INTEGER) WHEN is_preterm THEN 36 ELSE 37 END AS gestational_age_weeks,
        CASE WHEN is_lbw IS NULL THEN CAST(NULL AS INTEGER) WHEN is_lbw THEN 2400 ELSE 3000 END AS birth_weight_g,
        CASE row_id WHEN 3 THEN 'unknown' WHEN 5 THEN 'invalid' ELSE 'valid' END AS gestational_age_status,
        CASE row_id WHEN 4 THEN 'unknown' WHEN 5 THEN 'not_in_layout' ELSE 'valid' END AS birth_weight_status,
        CASE WHEN row_id = 1 THEN 'imputed' ELSE 'valid' END AS infant_sex_status,
        'valid' AS plurality_status, 'nchs_natality' AS source_system,
        CASE row_id WHEN 1 THEN ARRAY['sex_imputed', 'flag_demo', 'flag_demo']
            WHEN 2 THEN ARRAY['flag_demo'] WHEN 5 THEN ARRAY['age_imputed']
            WHEN 6 THEN ARRAY['flag_demo'] ELSE CAST(ARRAY[] AS ARRAY(VARCHAR)) END AS quality_flags
    FROM ({{ mart_fixture('fact_birth_outcome') }})
{% endmacro %}

{% macro dq_silver_fixture() %}
    WITH keys AS (
        SELECT y.data_year, r.pass, f.source_file_kind,
            'fixture_' || CAST(y.data_year AS VARCHAR) || '_' || CAST(r.pass AS VARCHAR) AS run_id,
            TIMESTAMP '2026-01-01 00:00:00.000000 UTC' + r.pass * INTERVAL '1' DAY AS measured_at,
            CAST((CASE WHEN f.source_file_kind = 'us' THEN 100 ELSE 20 END) + r.pass AS BIGINT) AS n
        FROM (VALUES (2021), (2022), (2023), (2024)) AS y(data_year)
        CROSS JOIN (VALUES (1), (2)) AS r(pass) CROSS JOIN (VALUES ('us'), ('territories')) AS f(source_file_kind)
    ), catalog AS (
        SELECT 'birth_event' AS table_name, '*' AS variable, 'row_count' AS metric
        {% for variable, definition in dq_subjects().items() %}
        {% for state in ['unknown', 'not_reported', 'not_applicable', 'imputed', 'invalid'] %}
            UNION ALL SELECT '{{ definition[1] }}', '{{ variable }}', '{{ state }}_rate'
        {% endfor %}
        {% endfor %}
    ), counts AS (
        SELECT k.*, c.*,
            CASE WHEN metric = 'row_count' THEN n
                WHEN variable = 'gestational_age_weeks' AND metric = 'unknown_rate' THEN 5
                WHEN variable = 'mother_education' AND metric = 'not_reported_rate' THEN 3
                WHEN variable = 'mother_age_years' AND metric = 'imputed_rate' THEN 1
                WHEN variable = 'birth_weight_g' AND metric = 'invalid_rate' THEN 1
                ELSE CAST(0 AS BIGINT) END AS numerator,
            CASE WHEN metric = 'row_count' THEN CAST(NULL AS BIGINT)
                {% if var('dq_fixture_fault', '') == 'bad_denominator' %}
                WHEN metric = 'unknown_rate' THEN CAST(0 AS BIGINT)
                {% endif %}
                ELSE n END AS denominator
        FROM keys AS k CROSS JOIN catalog AS c
    ), observations AS (
        SELECT run_id, measured_at, 'after_cleaning' AS stage, table_name, 'nchs_natality' AS source_system,
            source_file_kind, data_year, variable, metric, numerator, denominator,
            CASE WHEN denominator IS NULL THEN CAST(numerator AS DOUBLE)
                ELSE CAST(numerator AS DOUBLE) * 100 / NULLIF(denominator, 0) END AS metric_value,
            CAST(NULL AS DOUBLE) AS threshold,
            CASE WHEN metric = 'invalid_rate' AND numerator > 0 THEN 'warn'
                WHEN metric = 'invalid_rate' THEN 'pass' ELSE 'info' END AS status,
            CAST(NULL AS VARCHAR) AS rule_id, '0.1.4' AS silver_contract_version
        FROM counts
    )
    SELECT * FROM observations
    UNION ALL
    SELECT run_id, measured_at, stage, table_name, 'sim_nchs_2021', source_file_kind, data_year,
        variable, metric, numerator, denominator, metric_value, threshold, status, rule_id, silver_contract_version
    FROM observations WHERE data_year = 2021 AND source_file_kind = 'us' AND run_id = 'fixture_2021_1' AND metric = 'row_count'
    UNION ALL
    SELECT run_id, measured_at, 'before_cleaning', table_name, source_system, source_file_kind, data_year,
        variable, metric, numerator, denominator, metric_value, threshold, status, rule_id, silver_contract_version
    FROM observations WHERE data_year = 2021 AND source_file_kind = 'us' AND run_id = 'fixture_2021_1' AND metric = 'row_count'
    {% if var('dq_fixture_fault', '') == 'duplicate_observation' %}
        UNION ALL SELECT * FROM observations WHERE data_year = 2021 AND source_file_kind = 'us'
            AND run_id = 'fixture_2021_1' AND metric = 'row_count'
    {% endif %}
{% endmacro %}
