{#- Internal staging for simulated multi-source NCHS 2021 fault injection
    (docs/silver/contract.md section 9, R2 fallback).
    Draws a deterministic 10,000-row clean baseline sample from 2021 stg_nchs_natality and
    injects controlled errors across two simulated sources (sim_registry_a, sim_registry_b)
    covering schema/unit drift (weight in lb -> G05), missingness spikes (G12), exact and
    retry-batch duplicates (G11, G02), cross-source conflicts (D6) and domain/consistency
    errors (G03, G04, G05, G06, G07, G09). Never touches silver.birth_event. -#}
-- noqa: disable=LT02
{{ config(
    materialized='table',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session(),
) }}

{%- set raw_columns = nchs_raw_columns() -%}
{%- set overridden_cols = [
    'dob_yy', 'dob_mm', 'sex', 'dplural', 'setorder_r', 'restatus',
    'oegest_comb', 'oegest_r3', 'combgest', 'dbwt', 'bwtr4', 'meduc',
] -%}

WITH clean_pool AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality') }}
    WHERE
        data_year = 2021
        AND source_file_kind = 'us'
        -- Uniform ~2.3 % SHA-256 prefix (~85k rows) keeps the deterministic sort tiny in RAM
        AND substr(record_key, 1, 2) < '06'
        AND NOT is_g03_violation
        AND NOT is_exact_duplicate
        AND gestational_age_status = 'valid'
        AND birth_weight_status = 'valid'
        AND birth_weight_g BETWEEN 1500 AND 7500
        AND infant_sex_status = 'valid'
        AND plurality_status = 'valid'
        AND residence_status_status = 'valid'
        AND NOT is_g06_ptb_recode_mismatch
        AND NOT is_g07_bw_recode_mismatch
        AND NOT is_g09_set_order_over_plurality
        AND trim(raw_meduc) IN ('1', '2', '3', '4', '5', '6', '7', '8')
        AND trim(raw_f_meduc) = '1'
),

base_sample AS (
    SELECT ranked.*
    FROM (
        SELECT
            clean_pool.*,
            row_number() OVER (ORDER BY clean_pool.record_key) AS sample_idx
        FROM clean_pool
    ) AS ranked
    WHERE ranked.sample_idx <= 10000
),

-- Primary simulated source (sim_registry_a) + duplicate copies + secondary source (sim_registry_b)
injected_raw AS (
    SELECT
        b.sample_idx,
        1 AS copy_num,
        'sim_registry_a' AS source_system,
        b.record_key AS origin_record_key,
        b.source_file_kind,
        b.data_year,
        'sim_reg_a_2021_v1' AS _source_version,
        's3://raw-files/simulated/sim_registry_a_2021.txt' AS _source_file,
        'batch-sim-a-001' AS _batch_id,
        TIMESTAMP '2026-12-07 08:00:00 UTC' AS sim_ingested_at,
        b.birth_weight_g AS origin_birth_weight_g,
        b.gestational_age_weeks AS origin_gestational_age_weeks,
        b.raw_dob_yy AS orig_dob_yy,
        b.raw_dob_mm AS orig_dob_mm,
        b.raw_sex AS orig_sex,
        b.raw_dplural AS orig_dplural,
        b.raw_setorder_r AS orig_setorder_r,
        b.raw_restatus AS orig_restatus,
        b.raw_oegest_comb AS orig_oegest_comb,
        b.raw_oegest_r3 AS orig_oegest_r3,
        b.raw_combgest AS orig_combgest,
        b.raw_dbwt AS orig_dbwt,
        b.raw_bwtr4 AS orig_bwtr4,
        b.raw_meduc AS orig_meduc,
        -- G03 (1..50): invalid birth year or month
        IF(b.sample_idx BETWEEN 1 AND 25, '2020', b.raw_dob_yy) AS dob_yy,
        IF(b.sample_idx BETWEEN 26 AND 50, '13', b.raw_dob_mm) AS dob_mm,
        -- G04 (51..110): invalid categorical codes
        IF(b.sample_idx BETWEEN 51 AND 70, 'Z', b.raw_sex) AS sex,
        CASE
            WHEN b.sample_idx BETWEEN 71 AND 90 THEN '9'
            WHEN b.sample_idx BETWEEN 291 AND 330 THEN '2'
            WHEN b.sample_idx BETWEEN 331 AND 340 THEN '4'
            ELSE b.raw_dplural
        END AS dplural,
        CASE
            WHEN b.sample_idx BETWEEN 71 AND 90 THEN '9'
            WHEN b.sample_idx BETWEEN 291 AND 330 THEN '3'
            WHEN b.sample_idx BETWEEN 331 AND 340 THEN '5'
            ELSE b.raw_setorder_r
        END AS setorder_r,
        IF(b.sample_idx BETWEEN 91 AND 110, '9', b.raw_restatus) AS restatus,
        -- G05 (111..130) & G12 missingness spike (451..1450)
        CASE
            WHEN b.sample_idx BETWEEN 111 AND 130 THEN '12'
            WHEN b.sample_idx BETWEEN 451 AND 1450 THEN '99'
            ELSE b.raw_oegest_comb
        END AS oegest_comb,
        -- G06 (191..240) recode mismatch & G12 missingness consistency
        CASE
            WHEN b.sample_idx BETWEEN 191 AND 240
                THEN IF(b.gestational_age_weeks < 37, '2', '1')
            WHEN b.sample_idx BETWEEN 451 AND 1450 THEN '3'
            ELSE b.raw_oegest_r3
        END AS oegest_r3,
        IF(b.sample_idx BETWEEN 131 AND 150, '52', b.raw_combgest) AS combgest,
        -- G05 domain/non-numeric (151..170), pound unit drift (171..190),
        -- D6 older conflicting weight (401..450), G12 missingness spike (1451..2450)
        CASE
            WHEN b.sample_idx BETWEEN 151 AND 160 THEN '9000'
            WHEN b.sample_idx BETWEEN 161 AND 170 THEN '12a4'
            WHEN b.sample_idx BETWEEN 171 AND 190
                THEN lpad(
                    CAST(CAST(round(b.birth_weight_g / 453.592) AS INTEGER) AS VARCHAR), 4, '0'
                )
            WHEN b.sample_idx BETWEEN 401 AND 450
                THEN lpad(CAST(b.birth_weight_g + 350 AS VARCHAR), 4, '0')
            WHEN b.sample_idx BETWEEN 1451 AND 2450 THEN '9999'
            ELSE b.raw_dbwt
        END AS dbwt,
        CASE
            WHEN b.sample_idx BETWEEN 241 AND 290
                THEN IF(b.birth_weight_g < 2500, '3', '2')
            WHEN b.sample_idx BETWEEN 401 AND 450
                THEN CASE
                    WHEN b.birth_weight_g + 350 < 1500 THEN '1'
                    WHEN b.birth_weight_g + 350 < 2500 THEN '2'
                    ELSE '3'
                END
            WHEN b.sample_idx BETWEEN 1451 AND 2450 THEN '4'
            ELSE b.raw_bwtr4
        END AS bwtr4,
        IF(b.sample_idx BETWEEN 2451 AND 2950, '9', b.raw_meduc) AS meduc,
        {%- for c in raw_columns if c not in overridden_cols %}
        b.raw_{{ c }} AS {{ c }}{% if not loop.last %},{% endif %}
        {%- endfor %}
    FROM base_sample AS b

    UNION ALL

    -- G11 & G02 (341..380): 20 exact duplicates in same batch + 20 retry-batch duplicates
    SELECT
        b.sample_idx,
        2 AS copy_num,
        'sim_registry_a' AS source_system,
        b.record_key AS origin_record_key,
        b.source_file_kind,
        b.data_year,
        'sim_reg_a_2021_v1' AS _source_version,
        's3://raw-files/simulated/sim_registry_a_2021.txt' AS _source_file,
        IF(b.sample_idx <= 360, 'batch-sim-a-001', 'batch-sim-a-002-retry') AS _batch_id,
        TIMESTAMP '2026-12-07 08:05:00 UTC' AS sim_ingested_at,
        b.birth_weight_g AS origin_birth_weight_g,
        b.gestational_age_weeks AS origin_gestational_age_weeks,
        b.raw_dob_yy AS orig_dob_yy,
        b.raw_dob_mm AS orig_dob_mm,
        b.raw_sex AS orig_sex,
        b.raw_dplural AS orig_dplural,
        b.raw_setorder_r AS orig_setorder_r,
        b.raw_restatus AS orig_restatus,
        b.raw_oegest_comb AS orig_oegest_comb,
        b.raw_oegest_r3 AS orig_oegest_r3,
        b.raw_combgest AS orig_combgest,
        b.raw_dbwt AS orig_dbwt,
        b.raw_bwtr4 AS orig_bwtr4,
        b.raw_meduc AS orig_meduc,
        b.raw_dob_yy AS dob_yy,
        b.raw_dob_mm AS dob_mm,
        b.raw_sex AS sex,
        b.raw_dplural AS dplural,
        b.raw_setorder_r AS setorder_r,
        b.raw_restatus AS restatus,
        b.raw_oegest_comb AS oegest_comb,
        b.raw_oegest_r3 AS oegest_r3,
        b.raw_combgest AS combgest,
        b.raw_dbwt AS dbwt,
        b.raw_bwtr4 AS bwtr4,
        b.raw_meduc AS meduc,
        {%- for c in raw_columns if c not in overridden_cols %}
        b.raw_{{ c }} AS {{ c }}{% if not loop.last %},{% endif %}
        {%- endfor %}
    FROM base_sample AS b
    WHERE b.sample_idx BETWEEN 341 AND 380

    UNION ALL

    -- D6 (401..450): newer source sim_registry_b reporting the true uncorrupted DBWT
    SELECT
        b.sample_idx,
        1 AS copy_num,
        'sim_registry_b' AS source_system,
        b.record_key AS origin_record_key,
        b.source_file_kind,
        b.data_year,
        'sim_reg_b_2021_v1' AS _source_version,
        's3://raw-files/simulated/sim_registry_b_2021.txt' AS _source_file,
        'batch-sim-b-001' AS _batch_id,
        TIMESTAMP '2026-12-07 09:00:00 UTC' AS sim_ingested_at,
        b.birth_weight_g AS origin_birth_weight_g,
        b.gestational_age_weeks AS origin_gestational_age_weeks,
        b.raw_dob_yy AS orig_dob_yy,
        b.raw_dob_mm AS orig_dob_mm,
        b.raw_sex AS orig_sex,
        b.raw_dplural AS orig_dplural,
        b.raw_setorder_r AS orig_setorder_r,
        b.raw_restatus AS orig_restatus,
        b.raw_oegest_comb AS orig_oegest_comb,
        b.raw_oegest_r3 AS orig_oegest_r3,
        b.raw_combgest AS orig_combgest,
        b.raw_dbwt AS orig_dbwt,
        b.raw_bwtr4 AS orig_bwtr4,
        b.raw_meduc AS orig_meduc,
        b.raw_dob_yy AS dob_yy,
        b.raw_dob_mm AS dob_mm,
        b.raw_sex AS sex,
        b.raw_dplural AS dplural,
        b.raw_setorder_r AS setorder_r,
        b.raw_restatus AS restatus,
        b.raw_oegest_comb AS oegest_comb,
        b.raw_oegest_r3 AS oegest_r3,
        b.raw_combgest AS combgest,
        b.raw_dbwt AS dbwt,
        b.raw_bwtr4 AS bwtr4,
        b.raw_meduc AS meduc,
        {%- for c in raw_columns if c not in overridden_cols %}
        b.raw_{{ c }} AS {{ c }}{% if not loop.last %},{% endif %}
        {%- endfor %}
    FROM base_sample AS b
    WHERE b.sample_idx BETWEEN 401 AND 450
),

hashed AS (
    SELECT
        r.*,
        sha256(to_utf8(concat_ws(
            '|',
            r.origin_record_key,
            {%- for chunk in raw_columns | batch(40) %}
            concat_ws(
                '|',
                {%- for c in chunk %}
                coalesce(r.{{ c }}, ''){% if not loop.last %},{% endif %}
                {%- endfor %}
            ){% if not loop.last %},{% endif %}
            {%- endfor %}
        ))) AS row_sha256
    FROM injected_raw AS r
),

keyed AS (
    SELECT
        h.*,
        row_number() OVER (
            PARTITION BY h.source_system, h.data_year, h.source_file_kind, h.row_sha256
            ORDER BY h._batch_id, h.copy_num
        ) AS dup_ordinal,
        count(*) OVER (
            PARTITION BY h.source_system, h.data_year, h.source_file_kind, h.row_sha256
        ) > 1 AS is_exact_duplicate
    FROM hashed AS h
),

decoded AS (
    SELECT
        to_hex(sha256(to_utf8(concat_ws(
            '|', k.source_system, k.source_file_kind, CAST(k.data_year AS VARCHAR),
            k._source_version, to_hex(k.row_sha256), CAST(k.dup_ordinal AS VARCHAR)
        )))) AS record_key,
        k.origin_record_key,
        TRUE AS is_simulated,
        k.sample_idx,
        k.copy_num,
        k.source_system,
        k.source_file_kind,
        k.data_year,
        k._source_version,
        k._source_file,
        k._batch_id,
        k.sim_ingested_at,
        CAST(NULL AS BIGINT) AS _source_line,
        to_hex(k.row_sha256) AS source_row_hash,
        k.dup_ordinal,
        k.is_exact_duplicate,
        k.origin_birth_weight_g,
        k.origin_gestational_age_weeks,
        k.orig_dob_yy,
        k.orig_dob_mm,
        k.orig_sex,
        k.orig_dplural,
        k.orig_setorder_r,
        k.orig_restatus,
        k.orig_oegest_comb,
        k.orig_oegest_r3,
        k.orig_combgest,
        k.orig_dbwt,
        k.orig_bwtr4,
        k.orig_meduc,

        try_cast(trim(k.dob_yy) AS INTEGER) AS birth_year,
        {{ nchs_int('k.dob_mm', 1, 12) }} AS birth_month,
        {{ nchs_int('k.dob_wk', 1, 7) }} AS birth_weekday,
        (
            try_cast(trim(k.dob_yy) AS INTEGER) IS DISTINCT FROM k.data_year
            OR {{ nchs_int('k.dob_mm', 1, 12) }} IS NULL
        ) AS is_g03_violation,
        IF(k.source_file_kind = 'us', 'US', 'TERRITORY') AS geo_scope,
        IF(k.source_file_kind = 'territories', nullif(trim(k.octerr), '')) AS territory_code,
        {{ nchs_code('k.restatus', ['1', '2', '3', '4']) }} AS residence_status,
        {{ nchs_code_status('k.restatus', ['1', '2', '3', '4']) }} AS residence_status_status,
        nullif(trim(k.bfacil3), '') AS birth_place_recode,
        nullif(trim(coalesce(k.f_bfacil, k.f_facility)), '') AS birth_place_reporting_flag,

        {{ nchs_int('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_weeks,
        {{ nchs_int_status('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_status,
        {{ nchs_code('k.oegest_r3', ['1', '2']) }} AS oegest_r3_code,
        {{ nchs_int('k.combgest', 17, 47, ['99']) }} AS gestational_age_weeks_lmp,
        {{ nchs_int_status(
            'k.combgest', 17, 47, ['99'], imputed=nchs_is_imputed('k.compgst_imp')
        ) }} AS gestational_age_lmp_status,

        {{ nchs_int('k.dbwt', 227, 8165, ['9999']) }} AS birth_weight_g,
        {{ nchs_int_status('k.dbwt', 227, 8165, ['9999']) }} AS birth_weight_status,
        {{ nchs_code('k.bwtr4', ['1', '2', '3']) }} AS bwtr4_code,

        {{ nchs_code('k.sex', ['M', 'F']) }} AS infant_sex,
        {{ nchs_code_status('k.sex', ['M', 'F'], imputed=nchs_is_imputed('k.imp_sex')) }}
            AS infant_sex_status,
        {{ nchs_int('k.dplural', 1, 4) }} AS plurality,
        {{ nchs_int_status('k.dplural', 1, 4, imputed=nchs_is_imputed('k.imp_plur')) }}
            AS plurality_status,
        {{ nchs_int('k.setorder_r', 1, 5, ['9']) }} AS birth_order_in_set,
        CASE trim(k.dmeth_rec) WHEN '1' THEN 'vaginal' WHEN '2' THEN 'cesarean' END
            AS delivery_method,
        {{ nchs_yn('k.ilive') }} AS infant_living_at_report,

        {{ nchs_is_imputed('k.mage_impflg') }} AS is_mother_age_imputed,
        {{ nchs_is_imputed('k.mraceimp') }} AS is_mother_race_imputed,
        {{ nchs_is_imputed('k.mar_imp') }} AS is_marital_status_imputed,
        {{ nchs_is_imputed('k.imp_plur') }} AS is_plurality_imputed,
        {{ nchs_is_imputed('k.imp_sex') }} AS is_sex_imputed,
        {{ nchs_is_imputed('k.compgst_imp') }} AS is_lmp_gestation_imputed,

        {%- for c in raw_columns %}
        k.{{ c }} AS raw_{{ c }},
        {%- endfor %}

        '{{ var("silver_contract_version") }}' AS silver_contract_version,
        CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
    FROM keyed AS k
),

with_conflicts AS (
    SELECT
        d.*,
        -- D6: same origin_record_key across sources with conflicting DBWT -> keep newest
        min(d.birth_weight_g) OVER (PARTITION BY d.origin_record_key)
            IS DISTINCT FROM max(d.birth_weight_g) OVER (PARTITION BY d.origin_record_key)
            AS is_d6_conflict,
        row_number() OVER (
            PARTITION BY d.origin_record_key
            ORDER BY d.sim_ingested_at DESC, d.source_system DESC, d.dup_ordinal ASC
        ) AS origin_source_rank
    FROM decoded AS d
)

SELECT
    c.*,
    c.is_d6_conflict AND c.origin_source_rank > 1 AS is_d6_excluded,
    c.is_d6_conflict AND c.origin_source_rank = 1 AS is_d6_winner,
    c.gestational_age_status <> 'invalid' AND coalesce(
        (c.oegest_r3_code = '1' AND c.gestational_age_weeks >= 37)
        OR (c.oegest_r3_code = '2' AND c.gestational_age_weeks < 37)
        OR ((c.oegest_r3_code IS NULL) <> (c.gestational_age_weeks IS NULL)),
        FALSE
    ) AS is_g06_ptb_recode_mismatch,
    c.birth_weight_status <> 'invalid' AND coalesce(c.bwtr4_code, '4') <> CASE
        WHEN c.birth_weight_g IS NULL THEN '4'
        WHEN c.birth_weight_g < 1500 THEN '1'
        WHEN c.birth_weight_g < 2500 THEN '2'
        ELSE '3'
    END AS is_g07_bw_recode_mismatch,
    coalesce(c.plurality < 4 AND c.birth_order_in_set > c.plurality, FALSE)
        AS is_g09_set_order_over_plurality
FROM with_conflicts AS c
