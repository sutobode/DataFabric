{#- silver.maternal_factor: mother characteristics and risk factors, 1-1 with birth_event
    (docs/silver/contract.md 5.3, 7.1, 7.3). Every item has a *_status column (contract 3.2);
    a reporting flag F_* = '0' makes the item not_reported whatever its value.
    Code sets checked on the 2021 data (profile of 2026-12-07). -#}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
) }}

{#- Y/N/U/X items: (silver name, Bronze column, reporting flag) -#}
{%- set yn_items = [
    ('prepregnancy_diabetes', 'rf_pdiab', 'f_rf_pdiab'),
    ('gestational_diabetes', 'rf_gdiab', 'f_rf_gdiab'),
    ('prepregnancy_hypertension', 'rf_phype', 'f_rf_phyper'),
    ('gestational_hypertension', 'rf_ghype', 'f_rf_ghyper'),
    ('eclampsia', 'rf_ehype', 'f_rf_eclamp'),
    ('prior_preterm_birth', 'rf_ppterm', 'f_rf_ppb'),
    ('infertility_treatment', 'rf_inftr', 'f_rf_inft'),
    ('fertility_drugs', 'rf_fedrg', 'f_rf_inf_drg'),
    ('assisted_reproduction', 'rf_artec', 'f_rf_inf_art'),
    ('prior_cesarean', 'rf_cesar', 'f_rf_cesar'),
    ('smoked_during_pregnancy', 'cig_rec', 'f_tobaco'),
    ('wic', 'wic', 'f_wic'),
] -%}
{#- Integer items: (silver name, Bronze column, min, max, unknown codes, reporting flag) -#}
{%- set int_items = [
    ('prenatal_care_start_month', 'precare', 0, 10, ['99'], 'f_mpcb'),
    ('prenatal_visits', 'previs', 0, 98, ['99'], 'f_tpcv'),
    ('height_in', 'm_ht_in', 30, 78, ['99'], 'f_m_ht'),
    ('prepregnancy_weight_lb', 'pwgt_r', 75, 375, ['999'], 'f_pwgt'),
    ('weight_gain_lb', 'wtgain', 0, 98, ['99'], 'f_wtgain'),
    ('cigarettes_prepregnancy', 'cig_0', 0, 98, ['99'], 'f_cigs_0'),
    ('cigarettes_tri1', 'cig_1', 0, 98, ['99'], 'f_cigs_1'),
    ('cigarettes_tri2', 'cig_2', 0, 98, ['99'], 'f_cigs_2'),
    ('cigarettes_tri3', 'cig_3', 0, 98, ['99'], 'f_cigs_3'),
] -%}
{#- Categorical items: (silver name, Bronze column, valid codes, unknown codes, flag) -#}
{%- set code_items = [
    ('mother_hispanic', 'mhisp_r', ['0', '1', '2', '3', '4', '5'], ['9'], 'f_mhisp'),
    ('mother_race_hispanic', 'mracehisp', ['1', '2', '3', '4', '5', '6', '7'], ['8'], none),
    ('mother_education', 'meduc', ['1', '2', '3', '4', '5', '6', '7', '8'], ['9'], 'f_meduc'),
    ('payment_source', 'pay_rec', ['1', '2', '3', '4'], ['9'], 'f_pay_rec'),
] -%}

WITH stg AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality') }}
    WHERE
        data_year IN ({{ var('data_years') | join(', ') }})
        AND NOT is_g03_violation
)

SELECT
    stg.record_key,
    stg.data_year,

    -- age (MAGER 12 = 12 or younger, 50 = 50 or older)
    {{ nchs_int('stg.raw_mager', 12, 50) }} AS mother_age_years,
    {{ nchs_int_status('stg.raw_mager', 12, 50, imputed=nchs_is_imputed('stg.raw_mage_impflg')) }}
        AS mother_age_status,
    {{ nchs_code('stg.raw_mager9', ['1', '2', '3', '4', '5', '6', '7', '8', '9']) }}
        AS mother_age_group9,

    -- race (MRACE6 has no unknown code: missing race is imputed, flag MRACEIMP)
    {{ nchs_code('stg.raw_mrace6', ['1', '2', '3', '4', '5', '6']) }} AS mother_race6,
    {{ nchs_code_status(
        'stg.raw_mrace6', ['1', '2', '3', '4', '5', '6'],
        imputed=nchs_is_imputed('stg.raw_mraceimp')
    ) }} AS mother_race_status,

    -- marital status: blank DMAR with F_MAR_P = 0 is an area that does not collect it
    CASE trim(stg.raw_dmar) WHEN '1' THEN 'married' WHEN '2' THEN 'unmarried' END
        AS marital_status,
    CASE
        WHEN stg.raw_dmar IS NULL THEN 'not_in_layout'
        WHEN trim(stg.raw_dmar) = '' AND trim(stg.raw_f_mar_p) = '0' THEN 'not_reported'
        WHEN trim(stg.raw_dmar) = '' THEN 'unknown'
        WHEN trim(stg.raw_dmar) NOT IN ('1', '2') THEN 'invalid'
        WHEN {{ nchs_is_imputed('stg.raw_mar_imp') }} THEN 'imputed'
        ELSE 'valid'
    END AS marital_status_status,

    {%- for name, col, valid, unknown, flag in code_items %}
        {{ nchs_code('stg.raw_' ~ col, valid, flag=('stg.raw_' ~ flag) if flag else none) }}
            AS {{ name }},
    {{ nchs_code_status(
        'stg.raw_' ~ col, valid, unknown=unknown,
        flag=('stg.raw_' ~ flag) if flag else none
    ) }} AS {{ name }}_status,
    {%- endfor %}

    -- birth history
    {{ nchs_int('stg.raw_priorlive', 0, 98, ['99']) }} AS prior_live_births,
    {{ nchs_int('stg.raw_lbo_rec', 1, 8, ['9']) }} AS live_birth_order,
    {{ nchs_int('stg.raw_tbo_rec', 1, 8, ['9']) }} AS total_birth_order,

    {%- for name, col, lo, hi, unknown, flag in int_items %}
        {{ nchs_int('stg.raw_' ~ col, lo, hi, unknown, flag='stg.raw_' ~ flag) }} AS {{ name }},
        {{ nchs_int_status('stg.raw_' ~ col, lo, hi, unknown, flag='stg.raw_' ~ flag) }}
            AS {{ name }}_status,
    {%- endfor %}

    -- BMI (one decimal, 99.9 = unknown). UG2021 position 287: "Use reporting flag in field 282"
    -- (F_M_HT), applied to BMI and BMI_R alike (contract 0.3.0).
    CASE
        WHEN trim(stg.raw_f_m_ht) = '0' THEN NULL
        WHEN trim(stg.raw_bmi) = '99.9' THEN NULL
        WHEN try_cast(trim(stg.raw_bmi) AS DOUBLE) BETWEEN 13.0 AND 69.9
            THEN try_cast(trim(stg.raw_bmi) AS DOUBLE)
    END AS bmi,
    CASE
        WHEN stg.raw_bmi IS NULL THEN 'not_in_layout'
        WHEN trim(stg.raw_f_m_ht) = '0' THEN 'not_reported'
        WHEN trim(stg.raw_bmi) IN ('', '99.9') THEN 'unknown'
        WHEN NOT coalesce(try_cast(trim(stg.raw_bmi) AS DOUBLE) BETWEEN 13.0 AND 69.9, FALSE)
            THEN 'invalid'
        ELSE 'valid'
    END AS bmi_status,
    -- NCHS source recodes (UG2021): BMI_R 1-6 (9 unknown), WTGAIN_REC 1-5 (9 unknown)
    CASE
        WHEN trim(stg.raw_f_m_ht) = '0' THEN NULL
        WHEN trim(stg.raw_bmi_r) IN ('1', '2', '3', '4', '5', '6') THEN trim(stg.raw_bmi_r)
    END AS bmi_recode6,
    CASE
        WHEN stg.raw_bmi_r IS NULL THEN 'not_in_layout'
        WHEN trim(stg.raw_f_m_ht) = '0' THEN 'not_reported'
        WHEN trim(stg.raw_bmi_r) IN ('', '9') THEN 'unknown'
        WHEN trim(stg.raw_bmi_r) NOT IN ('1', '2', '3', '4', '5', '6') THEN 'invalid'
        ELSE 'valid'
    END AS bmi_recode6_status,
    {{ nchs_code('stg.raw_wtgain_rec', ['1', '2', '3', '4', '5'], flag='stg.raw_f_wtgain') }}
        AS weight_gain_recode5,
    {{ nchs_code_status(
        'stg.raw_wtgain_rec', ['1', '2', '3', '4', '5'], unknown=['9'], flag='stg.raw_f_wtgain'
    ) }} AS weight_gain_recode5_status,

    {%- for name, col, flag in yn_items %}
        {{ nchs_yn('stg.raw_' ~ col, flag='stg.raw_' ~ flag) }} AS {{ name }},
        {{ nchs_yn_status('stg.raw_' ~ col, flag='stg.raw_' ~ flag) }} AS {{ name }}_status,
    {%- endfor %}

    stg.source_system,
    stg.source_file_kind,
    stg._source_version,
    stg._source_file,
    stg._batch_id,
    stg._source_line,
    stg.source_row_hash,
    stg.silver_contract_version,
    stg._silver_loaded_at
FROM stg
