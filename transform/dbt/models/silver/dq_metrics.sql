{#- silver.dq_metrics: data-quality metrics per run x year x file x variable
    (docs/silver/contract.md 5.5, 8). Append-only: every dbt run adds its rows (run_id =
    dbt invocation_id), so the history of quality over runs is kept. Read the latest run with
    run_id = (SELECT max_by(run_id, measured_at) ...).

    stage = before_cleaning: what a naive analysis of the raw codes gives (special codes such
            as 99 / 9999 read as numbers, unknown and not-collected rows kept in denominators)
    stage = after_cleaning:  the same metric on Silver with the contract definitions, plus the
            missing-state rates of every *_status column and the quarantine counts.
    Aggregates only, no individual rows; counts can be small, so suppress cells < 10 in Gold
    before publishing. -#}
-- Nested Jinja loops build the UNNEST arrays; sqlfluff cannot infer their indentation.
-- noqa: disable=LT02
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    pre_hook=trino_low_memory_session(),
) }}

{%- set years = var('data_years') | join(', ') -%}
{#- *_status columns measured in after_cleaning: (table, status column, variable) -#}
{%- set status_columns = [
    ('birth_event', 'gestational_age_status', 'gestational_age_weeks'),
    ('birth_event', 'birth_weight_status', 'birth_weight_g'),
    ('birth_event', 'infant_sex_status', 'infant_sex'),
    ('birth_event', 'plurality_status', 'plurality'),
    ('maternal_factor', 'mother_age_status', 'mother_age_years'),
    ('maternal_factor', 'mother_race_status', 'mother_race6'),
    ('maternal_factor', 'marital_status_status', 'marital_status'),
    ('maternal_factor', 'mother_hispanic_status', 'mother_hispanic'),
    ('maternal_factor', 'mother_race_hispanic_status', 'mother_race_hispanic'),
    ('maternal_factor', 'mother_education_status', 'mother_education'),
    ('maternal_factor', 'payment_source_status', 'payment_source'),
    ('maternal_factor', 'prenatal_care_start_month_status', 'prenatal_care_start_month'),
    ('maternal_factor', 'prenatal_visits_status', 'prenatal_visits'),
    ('maternal_factor', 'height_in_status', 'height_in'),
    ('maternal_factor', 'prepregnancy_weight_lb_status', 'prepregnancy_weight_lb'),
    ('maternal_factor', 'weight_gain_lb_status', 'weight_gain_lb'),
    ('maternal_factor', 'bmi_status', 'bmi'),
    ('maternal_factor', 'cigarettes_prepregnancy_status', 'cigarettes_prepregnancy'),
    ('maternal_factor', 'smoked_during_pregnancy_status', 'smoked_during_pregnancy'),
    ('maternal_factor', 'prepregnancy_diabetes_status', 'prepregnancy_diabetes'),
    ('maternal_factor', 'gestational_diabetes_status', 'gestational_diabetes'),
    ('maternal_factor', 'prepregnancy_hypertension_status', 'prepregnancy_hypertension'),
    ('maternal_factor', 'gestational_hypertension_status', 'gestational_hypertension'),
    ('maternal_factor', 'eclampsia_status', 'eclampsia'),
    ('maternal_factor', 'prior_preterm_birth_status', 'prior_preterm_birth'),
    ('maternal_factor', 'infertility_treatment_status', 'infertility_treatment'),
    ('maternal_factor', 'fertility_drugs_status', 'fertility_drugs'),
    ('maternal_factor', 'assisted_reproduction_status', 'assisted_reproduction'),
    ('maternal_factor', 'prior_cesarean_status', 'prior_cesarean'),
    ('maternal_factor', 'wic_status', 'wic'),
] -%}
{%- set states = ['unknown', 'not_reported', 'not_applicable', 'imputed', 'invalid'] -%}

{#- Paired metrics (variable, metric, naive numerator / denominator on the raw codes,
    contract numerator / denominator on Silver). Rates are in percent, means in units. -#}
{%- set paired = [
    ('is_preterm', 'ptb_rate',
        "count_if(try_cast(trim(s.raw_oegest_comb) AS INTEGER) < 37)", "count(*)",
        "count_if(b.is_preterm)", "count(b.is_preterm)"),
    ('is_lbw', 'lbw_rate',
        "count_if(try_cast(trim(s.raw_dbwt) AS INTEGER) < 2500)", "count(*)",
        "count_if(b.is_lbw)", "count(b.is_lbw)"),
    ('gestational_age_weeks', 'mean',
        "sum(try_cast(trim(s.raw_oegest_comb) AS INTEGER))",
        "count(try_cast(trim(s.raw_oegest_comb) AS INTEGER))",
        "sum(b.gestational_age_weeks)", "count(b.gestational_age_weeks)"),
    ('birth_weight_g', 'mean',
        "sum(try_cast(trim(s.raw_dbwt) AS INTEGER))", "count(try_cast(trim(s.raw_dbwt) AS INTEGER))",
        "sum(b.birth_weight_g)", "count(b.birth_weight_g)"),
    ('smoked_during_pregnancy', 'smoking_rate',
        "count_if(trim(s.raw_cig_rec) = 'Y')", "count(*)",
        "count_if(m.smoked_during_pregnancy)", "count(m.smoked_during_pregnancy)"),
    ('marital_status', 'unmarried_rate',
        "count_if(trim(s.raw_dmar) = '2')", "count(*)",
        "count_if(m.marital_status = 'unmarried')", "count(m.marital_status)"),
    ('mother_education', 'bachelor_or_higher_rate',
        "count_if(trim(s.raw_meduc) IN ('6', '7', '8'))", "count(*)",
        "count_if(m.mother_education IN ('6', '7', '8'))", "count(m.mother_education)"),
] -%}

WITH stg AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality') }}
    WHERE data_year IN ({{ years }})
),

be AS (
    SELECT *
    FROM {{ ref('birth_event') }}
    WHERE data_year IN ({{ years }})
),

mf AS (
    SELECT *
    FROM {{ ref('maternal_factor') }}
    WHERE data_year IN ({{ years }})
),

-- before_cleaning: naive reading of the raw codes (every Bronze row, incl. excluded ones)
before_agg AS (
    SELECT
        s.data_year,
        s.source_file_kind,
        count(*) AS n_rows,
        count_if(s.is_exact_duplicate) AS n_exact_duplicates,
        {%- for var_name, metric, bn, bd, an, ad in paired %}
        {{ bn }} AS num_{{ loop.index }},
        {{ bd }} AS den_{{ loop.index }}{% if not loop.last %},{% endif %}
        {%- endfor %}
    FROM stg AS s
    GROUP BY s.data_year, s.source_file_kind
),

before_rows AS (
    SELECT
        a.data_year,
        a.source_file_kind,
        x.variable,
        x.metric,
        x.numerator,
        x.denominator
    FROM before_agg AS a
    CROSS JOIN UNNEST(ARRAY[
        ROW('*', 'row_count', a.n_rows, CAST(NULL AS BIGINT)),
        ROW('*', 'duplicate_row_count', a.n_exact_duplicates, CAST(NULL AS BIGINT)),
        {%- for var_name, metric, bn, bd, an, ad in paired %}
        ROW('{{ var_name }}', '{{ metric }}', a.num_{{ loop.index }}, a.den_{{ loop.index }})
        {%- if not loop.last %},{% endif %}
        {%- endfor %}
    ]) AS x (variable, metric, numerator, denominator)
),

-- after_cleaning: contract definitions on Silver
after_paired_agg AS (
    SELECT
        b.data_year,
        b.source_file_kind,
        count(*) AS n_rows,
        {%- for var_name, metric, bn, bd, an, ad in paired %}
        {{ an }} AS num_{{ loop.index }},
        {{ ad }} AS den_{{ loop.index }}{% if not loop.last %},{% endif %}
        {%- endfor %}
    FROM be AS b
    INNER JOIN mf AS m ON b.record_key = m.record_key AND b.data_year = m.data_year
    GROUP BY b.data_year, b.source_file_kind
),

{%- for table in ['birth_event', 'maternal_factor'] %}
{%- set cols = status_columns | selectattr(0, 'equalto', table) | list %}

status_agg_{{ table }} AS (
    SELECT
        t.data_year,
        t.source_file_kind,
        count(*) AS n_rows,
        {%- for _, status_col, var_name in cols %}
        {%- set outer_last = loop.last %}
        {%- for state in states %}
        count_if(t.{{ status_col }} = '{{ state }}') AS {{ var_name }}__{{ state }}
        {%- if not (outer_last and loop.last) %},{% endif %}
        {%- endfor %}
        {%- endfor %}
    FROM {{ 'be' if table == 'birth_event' else 'mf' }} AS t
    GROUP BY t.data_year, t.source_file_kind
),
{%- endfor %}

after_rows AS (
    SELECT
        a.data_year,
        a.source_file_kind,
        x.variable,
        x.metric,
        x.numerator,
        x.denominator
    FROM after_paired_agg AS a
    CROSS JOIN UNNEST(ARRAY[
        ROW('*', 'row_count', a.n_rows, CAST(NULL AS BIGINT)),
        {%- for var_name, metric, bn, bd, an, ad in paired %}
        ROW('{{ var_name }}', '{{ metric }}', a.num_{{ loop.index }}, a.den_{{ loop.index }})
        {%- if not loop.last %},{% endif %}
        {%- endfor %}
    ]) AS x (variable, metric, numerator, denominator)
    {%- for table in ['birth_event', 'maternal_factor'] %}
    {%- set cols = status_columns | selectattr(0, 'equalto', table) | list %}
    UNION ALL
    SELECT
        a.data_year,
        a.source_file_kind,
        x.variable,
        x.metric,
        x.numerator,
        x.denominator
    FROM status_agg_{{ table }} AS a
    CROSS JOIN UNNEST(ARRAY[
        {%- for _, status_col, var_name in cols %}
        {%- set outer_last = loop.last %}
        {%- for state in states %}
        ROW('{{ var_name }}', '{{ state }}_rate', a.{{ var_name }}__{{ state }}, a.n_rows)
        {%- if not (outer_last and loop.last) %},{% endif %}
        {%- endfor %}
        {%- endfor %}
    ]) AS x (variable, metric, numerator, denominator)
    {%- endfor %}
),

quarantine_rows AS (
    SELECT
        q.data_year,
        q.source_file_kind,
        coalesce(q.column_name, '*') AS variable,
        q.action || '_count' AS metric,
        count(*) AS numerator,
        CAST(NULL AS BIGINT) AS denominator,
        q.rule_id
    FROM {{ ref('quarantine__birth_event') }} AS q
    WHERE q.data_year IN ({{ years }})
    GROUP BY q.data_year, q.source_file_kind, coalesce(q.column_name, '*'), q.action, q.rule_id
),

all_rows AS (
    SELECT
        'before_cleaning' AS stage,
        'stg_nchs_natality' AS table_name,
        before_rows.*,
        CAST(NULL AS VARCHAR) AS rule_id
    FROM before_rows
    UNION ALL
    SELECT
        'after_cleaning' AS stage,
        IF(after_rows.variable IN ('*', 'is_preterm', 'is_lbw', 'gestational_age_weeks',
            'birth_weight_g', 'infant_sex', 'plurality'), 'birth_event', 'maternal_factor')
            AS table_name,
        after_rows.*,
        CAST(NULL AS VARCHAR) AS rule_id
    FROM after_rows
    UNION ALL
    SELECT
        'after_cleaning' AS stage,
        'quarantine__birth_event' AS table_name,
        quarantine_rows.*
    FROM quarantine_rows
),

with_values AS (
    SELECT
        r.*,
        CASE
            WHEN r.denominator IS NULL THEN CAST(r.numerator AS DOUBLE)
            WHEN r.denominator = 0 THEN NULL
            WHEN r.metric = 'mean' THEN CAST(r.numerator AS DOUBLE) / r.denominator
            ELSE 100.0 * r.numerator / r.denominator
        END AS metric_value
    FROM all_rows AS r
)

SELECT
    '{{ invocation_id }}' AS run_id,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS measured_at,
    v.stage,
    v.table_name,
    'nchs_natality' AS source_system,
    v.source_file_kind,
    v.data_year,
    v.variable,
    v.metric,
    v.numerator,
    v.denominator,
    v.metric_value,
    ref_kpi.tolerance_pp AS threshold,
    CASE
        -- G10: PTB / LBW of the US file against the reference rates
        WHEN {{ 'TRUE' if var('kpi_reference_check', true) else 'FALSE' }}
            AND ref_kpi.expected_pct IS NOT NULL
            THEN IF(
                abs(v.metric_value - ref_kpi.expected_pct) <= ref_kpi.tolerance_pp, 'pass', 'fail'
            )
        WHEN v.stage = 'after_cleaning' AND v.metric IN ('invalid_rate', 'excluded_count')
            THEN IF(v.numerator > 0, 'warn', 'pass')
        WHEN v.metric = 'duplicate_row_count' OR v.rule_id = 'G11'
            THEN IF(v.numerator > 0, 'warn', 'pass')
        ELSE 'info'
    END AS status,
    v.rule_id,
    '{{ var("silver_contract_version") }}' AS silver_contract_version
FROM with_values AS v
LEFT JOIN {{ ref('ref__kpi_reference') }} AS ref_kpi
    ON
        v.stage = 'after_cleaning'
        AND v.source_file_kind = 'us'
        AND v.data_year = ref_kpi.data_year
        AND v.metric = ref_kpi.metric
