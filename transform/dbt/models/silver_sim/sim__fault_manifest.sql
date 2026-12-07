{#- Ground-truth fault manifest for simulated 2021 records (docs/silver/contract.md 9.4).
    Derived strictly from the injection slice indices (sample_idx, copy_num, source_system),
    independent of the Silver quality gate expressions, so recall and precision measure true
    gate detection accuracy. -#}
{{ config(
    materialized='table',
    pre_hook=trino_low_memory_session(),
) }}

WITH stg AS (
    SELECT * FROM {{ ref('sim__stg_nchs') }}
)

-- G03: invalid birth year or month (sample_idx 1..50)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'out_of_domain' AS scenario,
    IF(s.sample_idx <= 25, 'wrong_birth_year', 'invalid_birth_month') AS error_type,
    CAST(NULL AS VARCHAR) AS column_name,
    'G03' AS expected_rule_id,
    'excluded' AS expected_action,
    concat_ws('-', s.orig_dob_yy, s.orig_dob_mm) AS original_value,
    concat_ws('-', s.raw_dob_yy, s.raw_dob_mm) AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 1 AND 50

UNION ALL

-- G04: invalid categorical codes (sample_idx 51..110)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'out_of_domain' AS scenario,
    'invalid_categorical_code' AS error_type,
    CASE
        WHEN s.sample_idx BETWEEN 51 AND 70 THEN 'infant_sex'
        WHEN s.sample_idx BETWEEN 71 AND 90 THEN 'plurality'
        ELSE 'residence_status'
    END AS column_name,
    'G04' AS expected_rule_id,
    'nulled' AS expected_action,
    CASE
        WHEN s.sample_idx BETWEEN 51 AND 70 THEN s.orig_sex
        WHEN s.sample_idx BETWEEN 71 AND 90 THEN s.orig_dplural
        ELSE s.orig_restatus
    END AS original_value,
    CASE
        WHEN s.sample_idx BETWEEN 51 AND 70 THEN s.raw_sex
        WHEN s.sample_idx BETWEEN 71 AND 90 THEN s.raw_dplural
        ELSE s.raw_restatus
    END AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 51 AND 110

UNION ALL

-- G05: continuous out of range, non-numeric, and pound unit drift (sample_idx 111..190)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    IF(s.sample_idx >= 171, 'schema_unit_drift', 'out_of_domain') AS scenario,
    CASE
        WHEN s.sample_idx BETWEEN 111 AND 150 THEN 'out_of_range_gestation'
        WHEN s.sample_idx BETWEEN 151 AND 160 THEN 'out_of_range_birth_weight'
        WHEN s.sample_idx BETWEEN 161 AND 170 THEN 'non_numeric_birth_weight'
        ELSE 'birth_weight_in_pounds'
    END AS error_type,
    CASE
        WHEN s.sample_idx BETWEEN 111 AND 130 THEN 'gestational_age_weeks'
        WHEN s.sample_idx BETWEEN 131 AND 150 THEN 'gestational_age_weeks_lmp'
        ELSE 'birth_weight_g'
    END AS column_name,
    'G05' AS expected_rule_id,
    'nulled' AS expected_action,
    CASE
        WHEN s.sample_idx BETWEEN 111 AND 130 THEN s.orig_oegest_comb
        WHEN s.sample_idx BETWEEN 131 AND 150 THEN s.orig_combgest
        ELSE s.orig_dbwt
    END AS original_value,
    CASE
        WHEN s.sample_idx BETWEEN 111 AND 130 THEN s.raw_oegest_comb
        WHEN s.sample_idx BETWEEN 131 AND 150 THEN s.raw_combgest
        ELSE s.raw_dbwt
    END AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 111 AND 190

UNION ALL

-- G06: OEGest_R3 contradicts OEGest_Comb (sample_idx 191..240)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'inconsistency' AS scenario,
    'ptb_recode_mismatch' AS error_type,
    'is_preterm' AS column_name,
    'G06' AS expected_rule_id,
    'flagged' AS expected_action,
    s.orig_oegest_r3 AS original_value,
    s.raw_oegest_r3 AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 191 AND 240

UNION ALL

-- G07: BWTR4 contradicts DBWT (sample_idx 241..290)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'inconsistency' AS scenario,
    'bw_recode_mismatch' AS error_type,
    'birth_weight_g' AS column_name,
    'G07' AS expected_rule_id,
    'flagged' AS expected_action,
    s.orig_bwtr4 AS original_value,
    s.raw_bwtr4 AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 241 AND 290

UNION ALL

-- G09: SETORDER_R exceeds DPLURAL when DPLURAL < 4 (sample_idx 291..330)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'inconsistency' AS scenario,
    'set_order_exceeds_plurality' AS error_type,
    'birth_order_in_set' AS column_name,
    'G09' AS expected_rule_id,
    'flagged' AS expected_action,
    concat_ws('/', s.orig_setorder_r, s.orig_dplural) AS original_value,
    concat_ws('/', s.raw_setorder_r, s.raw_dplural) AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 291 AND 330

UNION ALL

-- G11: exact & retry-batch duplicates (sample_idx 341..380, both copies = 80 rows)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'duplicate' AS scenario,
    IF(s.sample_idx <= 360, 'exact_duplicate_same_batch', 'duplicate_retry_batch') AS error_type,
    CAST(NULL AS VARCHAR) AS column_name,
    'G11' AS expected_rule_id,
    'flagged' AS expected_action,
    s.source_row_hash AS original_value,
    s.source_row_hash AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 341 AND 380

UNION ALL

-- D6: cross-source conflict on DBWT (sample_idx 401..450, both sources logged = 100 rows)
SELECT
    s.record_key,
    s.origin_record_key,
    s.source_system,
    s.data_year,
    'conflict' AS scenario,
    'cross_source_dbwt_conflict' AS error_type,
    'birth_weight_g' AS column_name,
    'D6' AS expected_rule_id,
    IF(s.source_system = 'sim_registry_a', 'excluded', 'flagged') AS expected_action,
    s.orig_dbwt AS original_value,
    s.raw_dbwt AS injected_value,
    TRUE AS is_simulated
FROM stg AS s
WHERE s.sample_idx BETWEEN 401 AND 450
