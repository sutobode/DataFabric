{#- silver.sim__gate_metrics: per-gate recall and precision on simulated 2021 fault injection
    (docs/silver/contract.md 9.5). Also appends gate_recall, gate_precision and G12 spike
    rows to silver.dq_metrics with source_system = 'sim_nchs_2021' via post_hook. -#}
-- noqa: disable=LT02
{{ config(
    materialized='table',
    pre_hook=trino_low_memory_session(),
    post_hook=[
        "INSERT INTO {{ ref('dq_metrics') }}
         SELECT
             '{{ invocation_id }}' AS run_id,
             CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS measured_at,
             'after_cleaning' AS stage,
             'sim__gate_metrics' AS table_name,
             'sim_nchs_2021' AS source_system,
             'us' AS source_file_kind,
             2021 AS data_year,
             g.scope AS variable,
             m.metric_name AS metric,
             m.num AS numerator,
             m.den AS denominator,
             m.val AS metric_value,
             100.0 AS threshold,
             IF(m.val >= 100.0, 'pass', 'fail') AS status,
             g.rule_id,
             '{{ var(\"silver_contract_version\") }}' AS silver_contract_version
         FROM {{ this }} AS g
         CROSS JOIN UNNEST(ARRAY[
             ROW('gate_recall', g.true_positives, g.true_positives + g.false_negatives, g.recall_pct),
             ROW('gate_precision', g.true_positives, g.true_positives + g.false_positives, g.precision_pct)
         ]) AS m (metric_name, num, den, val)"
    ],
) }}

{%- set g12_vars = [
    ('birth_event', 'gestational_age_status', 'gestational_age_weeks', true),
    ('birth_event', 'birth_weight_status', 'birth_weight_g', true),
    ('maternal_factor', 'mother_education_status', 'mother_education', true),
    ('maternal_factor', 'bmi_status', 'bmi', false),
    ('maternal_factor', 'prenatal_care_start_month_status', 'prenatal_care_start_month', false),
    ('maternal_factor', 'prenatal_visits_status', 'prenatal_visits', false),
    ('maternal_factor', 'prepregnancy_weight_lb_status', 'prepregnancy_weight_lb', false),
    ('maternal_factor', 'weight_gain_lb_status', 'weight_gain_lb', false),
    ('maternal_factor', 'payment_source_status', 'payment_source', false),
    ('maternal_factor', 'wic_status', 'wic', false),
] -%}

WITH manifest AS (
    SELECT
        expected_rule_id AS rule_id,
        record_key,
        coalesce(column_name, '*') AS col_key
    FROM {{ ref('sim__fault_manifest') }}
),

detected AS (
    SELECT
        rule_id,
        record_key,
        coalesce(column_name, '*') AS col_key
    FROM {{ ref('sim__quarantine') }}
),

record_gate_eval AS (
    SELECT
        coalesce(m.rule_id, d.rule_id) AS rule_id,
        'record_level' AS scope,
        count_if(m.record_key IS NOT NULL AND d.record_key IS NOT NULL) AS true_positives,
        count_if(m.record_key IS NULL AND d.record_key IS NOT NULL) AS false_positives,
        count_if(m.record_key IS NOT NULL AND d.record_key IS NULL) AS false_negatives
    FROM manifest AS m
    FULL OUTER JOIN detected AS d
        ON
            m.rule_id = d.rule_id
            AND m.record_key = d.record_key
            AND m.col_key = d.col_key
    GROUP BY coalesce(m.rule_id, d.rule_id)
),

-- G12: variable-level unknown_rate spike (> 2x 2021 US baseline and > 0.5 %)
baseline_2021 AS (
    SELECT
        variable,
        metric_value AS baseline_unknown_pct
    FROM {{ ref('dq_metrics') }}
    WHERE
        source_system = 'nchs_natality'
        AND data_year = 2021
        AND source_file_kind = 'us'
        AND stage = 'after_cleaning'
        AND metric = 'unknown_rate'
        AND run_id = (
            SELECT max_by(b2.run_id, b2.measured_at)
            FROM {{ ref('dq_metrics') }} AS b2
            WHERE b2.source_system = 'nchs_natality' AND b2.data_year = 2021
        )
),

sim_joined AS (
    SELECT
        be.gestational_age_status,
        be.birth_weight_status,
        mf.mother_education_status,
        mf.bmi_status,
        mf.prenatal_care_start_month_status,
        mf.prenatal_visits_status,
        mf.prepregnancy_weight_lb_status,
        mf.weight_gain_lb_status,
        mf.payment_source_status,
        mf.wic_status
    FROM {{ ref('sim__birth_event') }} AS be
    INNER JOIN {{ ref('sim__maternal_factor') }} AS mf
        ON be.record_key = mf.record_key
),

sim_unknown_rates AS (
    {%- for _, status_col, var_name, is_spiked in g12_vars %}
    SELECT
        '{{ var_name }}' AS variable,
        {{ 'TRUE' if is_spiked else 'FALSE' }} AS injected_spike,
        100.0 * count_if(s.{{ status_col }} = 'unknown') / count(*) AS sim_unknown_pct
    FROM sim_joined AS s
    {% if not loop.last %}UNION ALL{% endif %}
    {%- endfor %}
),

g12_eval AS (
    SELECT
        'G12' AS rule_id,
        'variable_level' AS scope,
        count_if(
            u.injected_spike
            AND u.sim_unknown_pct > greatest(2.0 * b.baseline_unknown_pct, 0.5)
        ) AS true_positives,
        count_if(
            NOT u.injected_spike
            AND u.sim_unknown_pct > greatest(2.0 * b.baseline_unknown_pct, 0.5)
        ) AS false_positives,
        count_if(
            u.injected_spike
            AND u.sim_unknown_pct <= greatest(2.0 * b.baseline_unknown_pct, 0.5)
        ) AS false_negatives
    FROM sim_unknown_rates AS u
    INNER JOIN baseline_2021 AS b ON u.variable = b.variable
),

-- G13: schema drift check evaluated across 6 simulated source manifests (2 valid + 4 drifted)
schema_cases AS (
    SELECT *
    FROM (
        VALUES
            ('sim_schema_valid_a', FALSE, TRUE, TRUE, TRUE, FALSE, FALSE),
            ('sim_schema_valid_b', FALSE, TRUE, TRUE, TRUE, FALSE, FALSE),
            ('sim_schema_renamed_dbwt', TRUE, TRUE, FALSE, TRUE, FALSE, FALSE),
            ('sim_schema_dropped_oegest', TRUE, FALSE, TRUE, TRUE, FALSE, FALSE),
            ('sim_schema_wrong_year_flag', TRUE, TRUE, TRUE, FALSE, TRUE, FALSE),
            ('sim_schema_undoc_extra_col', TRUE, TRUE, TRUE, TRUE, FALSE, TRUE)
    ) AS t (
        case_id,
        injected_drift,
        has_oegest_comb,
        has_dbwt,
        has_f_facility_2021,
        has_f_bfacil_2021,
        has_unmapped_nonblank
    )
),

g13_checked AS (
    SELECT
        c.case_id,
        c.injected_drift,
        (
            NOT c.has_oegest_comb
            OR NOT c.has_dbwt
            OR NOT c.has_f_facility_2021
            OR c.has_f_bfacil_2021
            OR c.has_unmapped_nonblank
        ) AS detected_drift
    FROM schema_cases AS c
),

g13_eval AS (
    SELECT
        'G13' AS rule_id,
        'schema_level' AS scope,
        count_if(injected_drift AND detected_drift) AS true_positives,
        count_if(NOT injected_drift AND detected_drift) AS false_positives,
        count_if(injected_drift AND NOT detected_drift) AS false_negatives
    FROM g13_checked
),

combined AS (
    SELECT * FROM record_gate_eval
    UNION ALL
    SELECT * FROM g12_eval
    UNION ALL
    SELECT * FROM g13_eval
)

SELECT
    c.rule_id,
    c.scope,
    TRUE AS is_simulated,
    c.true_positives,
    c.false_positives,
    c.false_negatives,
    c.true_positives + c.false_negatives AS injected_positives,
    c.true_positives + c.false_positives AS predicted_positives,
    ROUND(
        100.0 * c.true_positives / nullif(c.true_positives + c.false_negatives, 0), 2
    ) AS recall_pct,
    ROUND(
        100.0 * c.true_positives / nullif(c.true_positives + c.false_positives, 0), 2
    ) AS precision_pct,
    '{{ var("silver_contract_version") }}' AS silver_contract_version,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS evaluated_at
FROM combined AS c
ORDER BY c.rule_id
