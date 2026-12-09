{% macro dq_violation_predicate() %}
    publication_id IS DISTINCT FROM '{{ var("mart_publication_id", "") }}'
    OR metric_contract_version IS DISTINCT FROM 'dq_exploratory_0.1.0'
    OR source_layer NOT IN ('gold', 'silver') OR source_system <> 'nchs_natality'
    OR data_year NOT IN (2021, 2022, 2023, 2024)
    OR input_kind IS DISTINCT FROM '{{ "fixture" if var("mart_mode", "fixture") == "fixture" else "snapshot" }}'
    OR is_safe_for_public_serving IS DISTINCT FROM FALSE OR suppression_threshold IS NOT NULL OR is_suppressed IS NOT NULL
    OR suppression_policy_status IS DISTINCT FROM 'OPEN_M4_M6'
    OR numerator < 0 OR unit NOT IN ('records', 'percent')
    OR (unit = 'records' AND (denominator IS NOT NULL OR metric_value IS DISTINCT FROM CAST(numerator AS DOUBLE)))
    OR (unit = 'percent' AND (denominator IS NULL OR denominator < 0 OR numerator > denominator
        OR (denominator = 0 AND metric_value IS NOT NULL)
        OR (denominator > 0 AND (metric_value IS NULL OR ABS(metric_value - CAST(numerator AS DOUBLE) * 100 / denominator) > 1e-9))))
    OR (source_layer = 'gold' AND (
        source_snapshot_id IS DISTINCT FROM {{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }}
        OR foundation_publication_id IS DISTINCT FROM '{{ var("foundation_publication_id", "") }}'
        OR foundation_contract_version IS DISTINCT FROM '{{ var("dq_foundation_contract_version", "fixture") }}'
        OR upstream_contract_version IS NOT NULL OR metric_family <> 'analytical_completeness'
        OR subject_table <> 'fact_birth_outcome' OR stage <> 'foundation_profile' OR time_basis <> 'gold_run_start'
        OR run_id IS DISTINCT FROM '{{ var("mart_publication_id", "") }}' OR rule_id IS NOT NULL OR upstream_threshold IS NOT NULL
        OR measured_at IS DISTINCT FROM CAST(from_iso8601_timestamp('{{ var("dq_measured_at", "2000-01-01T00:00:00Z") }}') AS TIMESTAMP(6) WITH TIME ZONE)
        OR status IS DISTINCT FROM CASE WHEN denominator = 0 THEN 'no_data' ELSE 'info' END
        OR scope_id NOT IN ('whole_foundation', 'us_all_exploratory_v1', 'us_resident_exploratory_v1', 'us_singleton_exploratory_v1')
        OR scope_kind IS DISTINCT FROM CASE WHEN scope_id = 'whole_foundation' THEN 'whole_foundation' ELSE 'exploratory_cohort' END
        OR cohort_id IS DISTINCT FROM CASE WHEN scope_id <> 'whole_foundation' THEN scope_id END
        OR cohort_approval_status IS DISTINCT FROM CASE WHEN scope_id = 'whole_foundation' THEN 'NOT_APPLICABLE' ELSE 'OPEN_M4' END
        OR denominator_basis IS DISTINCT FROM CASE WHEN unit = 'records' THEN 'none' ELSE 'scope_birth_records' END
        OR source_relation IS DISTINCT FROM '{{ "fixture://foundation/fact_birth_outcome" if var("mart_mode", "fixture") == "fixture" else "lakehouse." ~ var("foundation_schema", "") ~ ".fact_birth_outcome" }}'
    ))
    OR (source_layer = 'silver' AND (
        source_snapshot_id IS DISTINCT FROM {{ var('silver_dq_snapshot', 0) }}
        OR foundation_publication_id IS NOT NULL OR foundation_contract_version IS NOT NULL
        OR metric_family <> 'upstream_pipeline' OR scope_kind <> 'whole_source_file' OR cohort_id IS NOT NULL
        OR cohort_approval_status <> 'NOT_APPLICABLE' OR stage <> 'after_cleaning' OR time_basis <> 'upstream_measurement'
        OR scope_id NOT IN ('file:us', 'file:territories') OR status NOT IN ('pass', 'warn', 'fail', 'info')
    ))
{% endmacro %}

{% test dq_invariants(model) %}SELECT * FROM {{ model }} WHERE {{ dq_violation_predicate() }}{% endtest %}

{% macro dq_acceptance() %}
    {% do mart_validate() %}
    {% do gold_low_memory() %}
    {% set model = ref('mart_data_quality') %}
    {% set sql %}SELECT * FROM {{ model }} WHERE {{ dq_violation_predicate() }} LIMIT 1{% endset %}
    {% do gold_assert_empty(sql, 'Mart metadata/rate/serving invariant failed') %}
    {% set sql %}
        WITH expected AS (
            SELECT {{ dq_silver_projection('d') }} FROM {{ dq_silver_input() }} AS d
            WHERE {{ dq_selected('d') }} AND d.data_year IN (2021, 2022, 2023, 2024)
        ), actual AS (SELECT * FROM {{ model }} WHERE source_layer = 'silver')
        (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
        UNION ALL (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
    {% endset %}
    {% do gold_assert_empty(sql, 'Exact Silver DQ history/passthrough mismatch') %}
    {% for year in var('mart_years') %}
    {% for scope in dq_scopes() %}
        {% set sql %}
            WITH totals AS (
                SELECT COUNT(*) AS n,
                    {% for id, definition in dq_registry().items() %}
                        {{ definition[3] }} AS m{{ loop.index }}{{ ',' if not loop.last }}
                    {% endfor %}
                FROM {{ mart_input('fact_birth_outcome') }} AS f
                WHERE f.data_year = {{ year }} AND f.publication_id = '{{ var("foundation_publication_id") }}'
                    {% if scope != 'whole_foundation' %}AND f.in_us_total{% endif %}
                    {% if scope == 'us_resident_exploratory_v1' %}AND f.in_cohort_resident{% endif %}
                    {% if scope == 'us_singleton_exploratory_v1' %}AND f.is_singleton{% endif %}
            ), expected AS (
                SELECT x.* FROM totals CROSS JOIN UNNEST(ARRAY[
                    {% for id, definition in dq_registry().items() %}
                        ROW('{{ id }}', '{{ definition[0] }}', '{{ definition[1] }}', '{{ definition[2] }}', m{{ loop.index }},
                            {% if definition[2] == 'records' %}CAST(NULL AS BIGINT){% else %}n{% endif %}){{ ',' if not loop.last }}
                    {% endfor %}
                ]) AS x(metric_id, variable, category, unit, numerator, denominator)
            ), actual AS (
                SELECT metric_id, variable, category, unit, numerator, denominator FROM {{ model }}
                WHERE source_layer = 'gold' AND data_year = {{ year }} AND scope_id = '{{ scope }}'
            )
            (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
            UNION ALL (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
        {% endset %}
        {% do gold_assert_empty(sql, 'Exact Foundation DQ reconciliation failed: ' ~ year ~ '/' ~ scope) %}
    {% endfor %}
    {{ log('DQ reconciliation passed: ' ~ year, info=true) }}
    {% endfor %}
    {% set sql %}
        WITH states AS (
            SELECT data_year, scope_id, variable, SUM(numerator) AS total_n, MIN(denominator) AS dmin, MAX(denominator) AS dmax,
                COUNT(*) AS states FROM {{ model }} WHERE source_layer = 'gold' AND metric_id LIKE 'gold.status_pct.%'
            GROUP BY 1, 2, 3
        ) SELECT * FROM states WHERE states <> 7 OR total_n <> dmin OR dmin <> dmax
    {% endset %}
    {% do gold_assert_empty(sql, 'Gold status partition/denominator failure') %}
    {% set sql %}
        SELECT data_year, scope_id, variable FROM {{ model }} WHERE source_layer = 'gold'
            AND (metric_id LIKE 'gold.known_pct.%' OR metric_id LIKE 'gold.missing_pct.%')
        GROUP BY 1, 2, 3 HAVING COUNT(*) <> 2 OR SUM(numerator) <> MAX(denominator)
    {% endset %}
    {% do gold_assert_empty(sql, 'Known/missing complement failure') %}
    {% if var('mart_mode') == 'fixture' %}
        {% set sql %}
            SELECT * FROM {{ model }} WHERE source_layer = 'gold' AND (
                (scope_id = 'us_singleton_exploratory_v1' AND data_year = 2024 AND
                    (numerator <> 0 OR (unit = 'percent' AND (denominator <> 0 OR metric_value IS NOT NULL OR status <> 'no_data'))))
                OR (scope_id = 'us_all_exploratory_v1' AND (
                    (metric_id = 'gold.row_count' AND numerator <> 6)
                    OR (metric_id = 'gold.known_pct.is_preterm' AND (numerator <> 4 OR denominator <> 6))
                    OR (metric_id = 'gold.missing_pct.birth_weight_g' AND numerator <> 2)
                    OR (metric_id = 'gold.education_eligible_pct' AND numerator <> 4)
                    OR (metric_id = 'gold.education_retained_ineligible_pct' AND numerator <> 1)
                    OR (metric_id = 'gold.quality_flag_pct.flag_demo' AND numerator <> 2)
                    OR (metric_id = 'gold.any_quality_flag_pct' AND numerator <> 3)
                    OR (metric_id = 'gold.status_pct.plurality.invalid' AND metric_value IS DISTINCT FROM DOUBLE '0')
                ))
            )
        {% endset %}
        {% do gold_assert_empty(sql, 'Hand-calculated DQ/duplicate-flag/empty-cohort fixture failed') %}
        {% set sql %}
            SELECT COUNT(*) FROM {{ model }} WHERE source_layer = 'silver'
            HAVING COUNT(*) <> 496 OR COUNT(DISTINCT run_id) <> 8 OR COUNT_IF(status = 'warn') <> 16
        {% endset %}
        {% do gold_assert_empty(sql, 'Upstream history/simulation exclusion fixture failed') %}
    {% endif %}
    {{ log('DQ acceptance passed; layers/scopes/runs remain separate and unpublished', info=true) }}
{% endmacro %}
