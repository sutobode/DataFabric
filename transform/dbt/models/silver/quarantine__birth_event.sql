{#- silver.quarantine__birth_event: one row per (record, rule) violation (contract 5.4, 8).
    action = excluded (record not in birth_event) | nulled (value set to NULL, status invalid)
           | flagged (kept as is, listed in birth_event.quality_flags).
    Individual-level data: internal use only, never on a dashboard.
    G08 (implausible gestational age / birth weight pair) waits for decision D5. -#}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
) }}

{#- (rule_id, severity, action, column_name, raw value expression, condition, reason) -#}
{%- set rules = [
    ('G03', 'error', 'excluded', none,
        "concat_ws('-', raw_dob_yy, raw_dob_mm)", 'is_g03_violation',
        'birth year differs from data_year or birth month not in 01-12'),
    ('G05', 'warning', 'nulled', 'gestational_age_weeks', 'raw_oegest_comb',
        "gestational_age_status = 'invalid'", 'OEGest_Comb outside 17-47 and not 99'),
    ('G05', 'warning', 'nulled', 'gestational_age_weeks_lmp', 'raw_combgest',
        "gestational_age_lmp_status = 'invalid'", 'COMBGEST outside 17-47 and not 99'),
    ('G05', 'warning', 'nulled', 'birth_weight_g', 'raw_dbwt',
        "birth_weight_status = 'invalid'", 'DBWT outside 227-8165 and not 9999'),
    ('G04', 'warning', 'nulled', 'plurality', 'raw_dplural',
        "plurality_status = 'invalid'", 'DPLURAL not in 1-4'),
    ('G04', 'warning', 'nulled', 'infant_sex', 'raw_sex',
        "infant_sex_status = 'invalid'", 'SEX not in M, F'),
    ('G04', 'warning', 'nulled', 'residence_status', 'raw_restatus',
        "residence_status_status = 'invalid'", 'RESTATUS not in 1-4'),
    ('G06', 'warning', 'flagged', 'is_preterm', "concat_ws('/', raw_oegest_r3, raw_oegest_comb)",
        'is_g06_ptb_recode_mismatch', 'OEGest_R3 inconsistent with OEGest_Comb'),
    ('G07', 'warning', 'flagged', 'birth_weight_g', "concat_ws('/', raw_bwtr4, raw_dbwt)",
        'is_g07_bw_recode_mismatch', 'BWTR4 inconsistent with DBWT'),
    ('G09', 'warning', 'flagged', 'birth_order_in_set', "concat_ws('/', raw_setorder_r, raw_dplural)",
        'is_g09_set_order_over_plurality', 'SETORDER_R greater than DPLURAL'),
    ('G11', 'warning', 'flagged', none, 'source_row_hash',
        'is_exact_duplicate', 'row identical to another row of the same year and file'),
] -%}

WITH stg AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality') }}
    WHERE data_year IN ({{ var('data_years') | join(', ') }})
)

{% for rule_id, severity, action, column_name, observed, condition, reason in rules %}
    SELECT
        stg.record_key,
        stg.data_year,
        stg.source_system,
        stg.source_file_kind,
        '{{ rule_id }}' AS rule_id,
        '{{ severity }}' AS severity,
        '{{ action }}' AS action,
        {% if column_name %}'{{ column_name }}'{% else %}CAST(NULL AS VARCHAR){% endif %}
            AS column_name,
        CAST({{ observed }} AS VARCHAR) AS observed_value,
        '{{ reason }}' AS reason,
        stg._silver_loaded_at AS detected_at,
        stg._source_version,
        stg._batch_id,
        stg._source_line,
        stg.source_row_hash,
        stg.silver_contract_version
    FROM stg
    WHERE
        {{ condition }}
        {%- if action != 'excluded' %}
            AND NOT stg.is_g03_violation
        {%- endif %}
    {% if not loop.last %}UNION ALL{% endif %}
{% endfor %}
