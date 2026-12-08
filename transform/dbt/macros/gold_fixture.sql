{# Synthetic canonical Silver inputs; no cleaning/parser logic. Ten distinct birth records. #}
{% macro gold_fixture(name) %}
    {% set fault = var('gold_fixture_fault', '') %}
    {% if name == 'ref__nchs_code' %}
        SELECT * FROM (VALUES
            ('meduc', '6', 'Bachelor', CAST(NULL AS VARCHAR), 2021, 2021),
            ('meduc', '6', 'Bachelor revised', CAST(NULL AS VARCHAR), 2022, 2024),
            ('meduc', '3', 'High school', 'Trung hoc', 2021, 2024)
            {% if fault == 'label_overlap' %}, ('meduc', '6', 'Overlap', 'Overlap', 2021, 2021){% endif %}
        ) AS r(variable, code, label_en, label_vi, valid_from_year, valid_to_year)
    {% else %}
        WITH cases AS (
            SELECT * FROM (VALUES
                ('a', 36, 2499, TRUE, TRUE, FALSE, FALSE, '6', 'valid'),
                ('b', 36, 2499, TRUE, TRUE, FALSE, FALSE, '6', 'valid'),
                ('c', 37, 2500, FALSE, FALSE, FALSE, FALSE, '3', 'imputed'),
                ('d', 32, 1499, TRUE, TRUE, TRUE, FALSE, '6', 'not_reported'),
                ('e', 31, 1500, TRUE, TRUE, FALSE, FALSE, NULL, 'unknown'),
                ('f', 27, 999, TRUE, TRUE, TRUE, TRUE, NULL, 'invalid'),
                ('g', 28, 1000, TRUE, TRUE, TRUE, FALSE, NULL, 'not_in_layout'),
                ('h', NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'not_applicable'),
                ('i', NULL, NULL, NULL, NULL, NULL, NULL, '6', 'valid'),
                ('j', NULL, NULL, NULL, NULL, NULL, NULL, '3', 'valid')
            ) AS t(record_key, ga, bw, ptb, lbw, vlbw, elbw, education, education_status)
        ), selected AS (
            SELECT * FROM cases
            {% if name == 'maternal_factor' and fault == 'missing_maternal' %} WHERE record_key <> 'b' {% endif %}
            {% if name == 'maternal_factor' and fault == 'duplicate_maternal' %}
                UNION ALL SELECT * FROM cases WHERE record_key = 'b'
            {% endif %}
        )
        SELECT {{ 'LOWER' if fault == 'noncanonical_key' else '' }}(TO_HEX(SHA256(TO_UTF8(record_key)))) AS record_key,
            y.data_year,
            {% if name == 'birth_event' %}
                y.data_year AS birth_year, 1 AS birth_month,
                CASE WHEN record_key = 'j' THEN 'TERRITORY' ELSE 'US' END AS geo_scope,
                CASE WHEN record_key = 'j' THEN 'PR' END AS territory_code,
                CASE WHEN record_key = 'i' THEN '4' ELSE '1' END AS residence_status,
                record_key <> 'j' AS in_us_total, TRUE AS in_cohort_occurrence,
                record_key <> 'i' AS in_cohort_resident,
                ga AS gestational_age_weeks,
                CASE record_key WHEN 'h' THEN 'unknown' WHEN 'i' THEN 'invalid'
                    WHEN 'j' THEN 'not_in_layout' ELSE 'valid' END AS gestational_age_status,
                CASE WHEN ga IS NULL THEN 'unknown' ELSE 'obstetric_estimate' END AS ga_method,
                ptb AS is_preterm, bw AS birth_weight_g,
                CASE record_key WHEN 'h' THEN 'unknown' WHEN 'i' THEN 'invalid'
                    WHEN 'j' THEN 'not_in_layout' ELSE 'valid' END AS birth_weight_status,
                CASE WHEN bw IS NULL THEN 'unknown' ELSE 'measured' END AS bw_method,
                lbw AS is_lbw, vlbw AS is_vlbw, elbw AS is_elbw,
                'F' AS infant_sex, 'imputed' AS infant_sex_status,
                2 AS plurality, 'imputed' AS plurality_status, FALSE AS is_singleton,
                ARRAY['sex_imputed', 'plurality_imputed', 'exact_duplicate_row'] AS quality_flags,
            {% else %}
                30 AS mother_age_years, 'imputed' AS mother_age_status,
                education AS mother_education, education_status AS mother_education_status,
            {% endif %}
            'nchs_natality' AS source_system,
            CASE WHEN record_key = 'j' THEN 'territories' ELSE 'us' END AS source_file_kind,
            '{{ 'bad' if name == 'maternal_factor' and fault == 'lineage' else 'fixture_v1' }}' AS _source_version,
            'fixture_batch' AS _batch_id, 'same_content' AS source_row_hash,
            '{{ var("gold_fixture_version", "0.2.1") }}' AS silver_contract_version,
            'fixture://synthetic' AS _source_file,
            CAST(NULL AS BIGINT) AS _source_line,
            TIMESTAMP '2026-12-07 00:00:00.000000 UTC' AS _silver_loaded_at
        FROM selected CROSS JOIN (
            VALUES {% for year in var('data_years', [2021]) %}({{ year }}){{ ', ' if not loop.last }}{% endfor %}
        ) AS y(data_year)
        {% if name == 'maternal_factor' and fault == 'missing_last_year' %}
            WHERE NOT (y.data_year = {{ var('data_years', [2021])[-1] }} AND record_key = 'b')
        {% endif %}
    {% endif %}
{% endmacro %}
