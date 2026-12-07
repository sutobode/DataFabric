{#- silver.birth_event: one row per NCHS live-birth record (docs/silver/contract.md 5.2).
    Records violating G03 (birth year/month) are excluded and listed in
    quarantine__birth_event; every other record is kept and only flagged. -#}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
) }}

WITH stg AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality') }}
    WHERE
        data_year IN ({{ var('data_years') | join(', ') }})
        AND NOT is_g03_violation
),

derived AS (
    SELECT
        stg.*,
        stg.gestational_age_weeks < 37 AS is_preterm,
        stg.birth_weight_g < 2500 AS is_lbw
    FROM stg
)

SELECT
    d.record_key,
    d.data_year,
    d.birth_year,
    d.birth_month,
    d.birth_weekday,
    d.geo_scope,
    d.territory_code,
    d.residence_status,
    d.birth_place_recode,
    d.birth_place_reporting_flag,

    d.gestational_age_weeks,
    d.gestational_age_status,
    IF(d.gestational_age_weeks IS NOT NULL, 'obstetric_estimate', 'unknown') AS ga_method,
    d.gestational_age_weeks_lmp,
    CASE
        WHEN d.gestational_age_weeks < 28 THEN 'extremely_preterm'
        WHEN d.gestational_age_weeks < 32 THEN 'very_preterm'
        WHEN d.gestational_age_weeks < 34 THEN 'moderate_preterm'
        WHEN d.gestational_age_weeks < 37 THEN 'late_preterm'
        WHEN d.gestational_age_weeks < 42 THEN 'term'
        WHEN d.gestational_age_weeks >= 42 THEN 'post_term'
    END AS gestational_age_category,
    d.is_preterm,

    d.birth_weight_g,
    d.birth_weight_status,
    IF(d.birth_weight_g IS NOT NULL, 'measured', 'unknown') AS bw_method,
    CASE
        WHEN d.birth_weight_g < 1000 THEN 'elbw'
        WHEN d.birth_weight_g < 1500 THEN 'vlbw'
        WHEN d.birth_weight_g < 2500 THEN 'lbw'
        WHEN d.birth_weight_g < 4000 THEN 'normal'
        WHEN d.birth_weight_g >= 4000 THEN 'macrosomia'
    END AS birth_weight_category,
    d.is_lbw,
    d.birth_weight_g < 1500 AS is_vlbw,
    d.birth_weight_g < 1000 AS is_elbw,

    d.infant_sex,
    d.infant_sex_status,
    d.plurality,
    d.plurality_status,
    d.plurality = 1 AS is_singleton,
    d.birth_order_in_set,
    d.delivery_method,
    d.infant_living_at_report,

    TRUE AS in_cohort_occurrence,
    coalesce(d.residence_status <> '4', FALSE) AS in_cohort_resident,
    d.geo_scope = 'US' AS in_us_total,

    CAST(1.0 AS DOUBLE) AS sample_weight,
    CAST(NULL AS VARCHAR) AS strata,
    CAST(NULL AS VARCHAR) AS cluster,
    filter(
        ARRAY[
            IF(d.is_mother_age_imputed, 'mother_age_imputed'),
            IF(d.is_mother_race_imputed, 'mother_race_imputed'),
            IF(d.is_marital_status_imputed, 'marital_status_imputed'),
            IF(d.is_plurality_imputed, 'plurality_imputed'),
            IF(d.is_sex_imputed, 'sex_imputed'),
            IF(d.is_lmp_gestation_imputed, 'lmp_gestation_imputed'),
            IF(d.is_g06_ptb_recode_mismatch, 'ptb_recode_mismatch'),
            IF(d.is_g07_bw_recode_mismatch, 'bw_recode_mismatch'),
            IF(d.is_g09_set_order_over_plurality, 'set_order_exceeds_plurality'),
            IF(d.is_exact_duplicate, 'exact_duplicate_row')
        ],
        f -> f IS NOT NULL
    ) AS quality_flags,

    d.source_system,
    d.source_file_kind,
    d._source_version,
    d._source_file,
    d._batch_id,
    d._source_line,
    d.source_row_hash,
    d.silver_contract_version,
    d._silver_loaded_at
FROM derived AS d
