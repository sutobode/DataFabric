{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH scopes AS (
    SELECT * FROM (VALUES {% for scope in dq_scopes() %}('{{ scope }}'){{ ', ' if not loop.last }}{% endfor %}) AS s(scope_id)
), aggregated AS (
    SELECT s.scope_id, COUNT(*) AS n_rows,
        {% for id, definition in dq_registry().items() %}
            {{ definition[3] }} AS m{{ loop.index }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM {{ mart_input('fact_birth_outcome') }} AS f CROSS JOIN scopes AS s
    WHERE f.data_year = CAST('__MART_YEAR__' AS INTEGER)
        AND f.publication_id = '{{ var("foundation_publication_id", "") }}'
        AND CASE s.scope_id WHEN 'whole_foundation' THEN TRUE
            {% for cohort in mart_cohorts() %}WHEN '{{ cohort }}' THEN {{ mart_filter('f', cohort) }}{% endfor %}
        END
    GROUP BY s.scope_id
), metrics AS (
    SELECT s.scope_id, x.* FROM scopes AS s LEFT JOIN aggregated AS a ON s.scope_id = a.scope_id
    CROSS JOIN UNNEST(ARRAY[
        {% for id, definition in dq_registry().items() %}
            ROW('{{ id }}', '{{ definition[0] }}', '{{ definition[1] }}', '{{ definition[2] }}',
                COALESCE(a.m{{ loop.index }}, CAST(0 AS BIGINT)),
                {% if definition[2] == 'records' %}CAST(NULL AS BIGINT){% else %}COALESCE(a.n_rows, CAST(0 AS BIGINT)){% endif %}){{ ',' if not loop.last }}
        {% endfor %}
    ]) AS x(metric_id, variable, category, unit, numerator, denominator)
)
SELECT
    CAST('{{ var("mart_publication_id", "") }}' AS VARCHAR) AS publication_id,
    CAST('dq_exploratory_0.1.0' AS VARCHAR) AS metric_contract_version,
    CAST('analytical_completeness' AS VARCHAR) AS metric_family, metric_id,
    CAST('__MART_YEAR__' AS INTEGER) AS data_year, CAST('gold' AS VARCHAR) AS source_layer,
    CAST('nchs_natality' AS VARCHAR) AS source_system,
    CAST('{{ "fixture://foundation/fact_birth_outcome" if var("mart_mode", "fixture") == "fixture" else "lakehouse." ~ var("foundation_schema", "") ~ ".fact_birth_outcome" }}' AS VARCHAR) AS source_relation,
    CAST({{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }} AS BIGINT) AS source_snapshot_id,
    CAST('{{ var("foundation_publication_id", "") }}' AS VARCHAR) AS foundation_publication_id,
    CAST('{{ var("dq_foundation_contract_version", "fixture") }}' AS VARCHAR) AS foundation_contract_version,
    CAST(NULL AS VARCHAR) AS upstream_contract_version,
    CASE WHEN scope_id = 'whole_foundation' THEN 'whole_foundation' ELSE 'exploratory_cohort' END AS scope_kind,
    scope_id, CASE WHEN scope_id <> 'whole_foundation' THEN scope_id END AS cohort_id,
    CAST('fact_birth_outcome' AS VARCHAR) AS subject_table, variable, category,
    CAST('foundation_profile' AS VARCHAR) AS stage, CAST('{{ var("mart_publication_id", "") }}' AS VARCHAR) AS run_id,
    CAST(from_iso8601_timestamp('{{ var("dq_measured_at", "2000-01-01T00:00:00Z") }}') AS TIMESTAMP(6) WITH TIME ZONE) AS measured_at,
    CAST('gold_run_start' AS VARCHAR) AS time_basis, numerator, denominator,
    CASE WHEN denominator IS NULL THEN CAST(numerator AS DOUBLE)
        ELSE CAST(numerator AS DOUBLE) * 100 / NULLIF(denominator, 0) END AS metric_value,
    unit, CASE WHEN unit = 'records' THEN 'none' ELSE 'scope_birth_records' END AS denominator_basis,
    CASE WHEN denominator = 0 THEN 'no_data' ELSE 'info' END AS status, CAST(NULL AS VARCHAR) AS rule_id,
    CAST(NULL AS DOUBLE) AS upstream_threshold,
    CASE WHEN scope_id = 'whole_foundation' THEN 'NOT_APPLICABLE' ELSE 'OPEN_M4' END AS cohort_approval_status,
    CAST('OPEN_M4_M6' AS VARCHAR) AS suppression_policy_status,
    CAST(NULL AS INTEGER) AS suppression_threshold, CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving,
    CAST('{{ "fixture" if var("mart_mode", "fixture") == "fixture" else "snapshot" }}' AS VARCHAR) AS input_kind
FROM metrics
UNION ALL
SELECT {{ dq_silver_projection('d') }} FROM {{ dq_silver_input() }} AS d
WHERE d.data_year = CAST('__MART_YEAR__' AS INTEGER) AND {{ dq_selected('d') }}
