{#- Internal staging for NCHS Natality (not part of the Silver interface, contract 1.1).
    Step 2 of 2: reads stg_nchs_natality__hashed (never Bronze directly).
    One row per Bronze row of the selected years (US + territories), with:
      - record_key / source_row_hash / duplicate ordinal (contract 4.1, option B)
      - the raw Bronze codes used downstream (for quarantine.observed_value)
      - decoded values + *_status for the core variables (contract 3.2, 7.1)
    birth_event, maternal_factor and quarantine__birth_event all read this table, so every
    decoding rule lives in exactly one place. -#}
{{ config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='append_new_columns',
    properties={'partitioning': "ARRAY['data_year']"},
    pre_hook=trino_low_memory_session() + ["{{ delete_data_years() }}"],
) }}

{%- set years = var('data_years') | join(', ') -%}
{%- set raw_columns = nchs_raw_columns() -%}
WITH hashed AS (
    SELECT *
    FROM {{ ref('stg_nchs_natality__hashed') }}
    WHERE data_year IN ({{ years }})
),

-- Exact duplicate rows (G11). Grouping on a BIGINT keeps the aggregation within the
-- 512 MB Trino query memory; the window below only sees the (rare) duplicate rows.
dup_hashes AS (
    SELECT
        data_year,
        source_file_kind,
        row_hash64
    FROM hashed
    GROUP BY data_year, source_file_kind, row_hash64
    HAVING count(*) > 1
),

singles AS (
    SELECT
        h.*,
        1 AS dup_ordinal,
        FALSE AS is_exact_duplicate
    FROM hashed AS h
    WHERE NOT EXISTS (
        SELECT 1
        FROM dup_hashes AS d
        WHERE
            d.data_year = h.data_year
            AND d.source_file_kind = h.source_file_kind
            AND d.row_hash64 = h.row_hash64
    )
),

dups AS (
    SELECT
        h.*,
        row_number() OVER (
            PARTITION BY h.data_year, h.source_file_kind, h.row_sha256 ORDER BY h._batch_id
        ) AS dup_ordinal,
        TRUE AS is_exact_duplicate
    FROM hashed AS h
    INNER JOIN dup_hashes AS d
        ON
            h.data_year = d.data_year
            AND h.source_file_kind = d.source_file_kind
            AND h.row_hash64 = d.row_hash64
),

keyed AS (
    SELECT * FROM singles
    UNION ALL
    SELECT * FROM dups
),

decoded AS (
    SELECT
        to_hex(sha256(to_utf8(concat_ws(
            '|', 'nchs_natality', k.source_file_kind, CAST(k.data_year AS VARCHAR),
            k._source_version, to_hex(k.row_sha256), CAST(k.dup_ordinal AS VARCHAR)
        )))) AS record_key,
        'nchs_natality' AS source_system,
        k.source_file_kind,
        k.data_year,
        k._source_version,
        k._source_file,
        k._batch_id,
        CAST(NULL AS BIGINT) AS _source_line,  -- filled once Bronze ships it (contract R1)
        to_hex(k.row_sha256) AS source_row_hash,
        k.dup_ordinal,
        k.is_exact_duplicate,

        -- time and place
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

        -- gestational age (obstetric estimate) and LMP-based gestation (never mixed)
        {{ nchs_int('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_weeks,
        {{ nchs_int_status('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_status,
        {{ nchs_code('k.oegest_r3', ['1', '2']) }} AS oegest_r3_code,
        {{ nchs_int('k.combgest', 17, 47, ['99']) }} AS gestational_age_weeks_lmp,
        {{ nchs_int_status(
            'k.combgest', 17, 47, ['99'], imputed=nchs_is_imputed('k.compgst_imp')
        ) }} AS gestational_age_lmp_status,

        -- birth weight
        {{ nchs_int('k.dbwt', 227, 8165, ['9999']) }} AS birth_weight_g,
        {{ nchs_int_status('k.dbwt', 227, 8165, ['9999']) }} AS birth_weight_status,
        {{ nchs_code('k.bwtr4', ['1', '2', '3']) }} AS bwtr4_code,

        -- infant
        {{ nchs_code('k.sex', ['M', 'F']) }} AS infant_sex,
        {{ nchs_code_status('k.sex', ['M', 'F'], imputed=nchs_is_imputed('k.imp_sex')) }}
            AS infant_sex_status,
        {{ nchs_int('k.dplural', 1, 4) }} AS plurality,
        {{ nchs_int_status('k.dplural', 1, 4, imputed=nchs_is_imputed('k.imp_plur')) }}
            AS plurality_status,
        -- SETORDER_R 9: singleton or unknown
        {{ nchs_int('k.setorder_r', 1, 5, ['9']) }} AS birth_order_in_set,
        CASE
            WHEN trim(k.f_dmeth_rec) = '0' THEN NULL  -- not_reported (contract 7.3)
            WHEN trim(k.dmeth_rec) = '1' THEN 'vaginal'
            WHEN trim(k.dmeth_rec) = '2' THEN 'cesarean'
        END AS delivery_method,
        {{ nchs_yn('k.ilive') }} AS infant_living_at_report,

        -- NCHS imputation flags (quality_flags)
        {{ nchs_is_imputed('k.mage_impflg') }} AS is_mother_age_imputed,
        {{ nchs_is_imputed('k.mraceimp') }} AS is_mother_race_imputed,
        {{ nchs_is_imputed('k.mar_imp') }} AS is_marital_status_imputed,
        {{ nchs_is_imputed('k.imp_plur') }} AS is_plurality_imputed,
        {{ nchs_is_imputed('k.imp_sex') }} AS is_sex_imputed,
        {{ nchs_is_imputed('k.compgst_imp') }} AS is_lmp_gestation_imputed,

        -- raw Bronze codes (untrimmed) for maternal_factor and quarantine.observed_value
        {%- for c in raw_columns %}
            k.{{ c }} AS raw_{{ c }},
        {%- endfor %}

        '{{ var("silver_contract_version") }}' AS silver_contract_version,
        CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
    FROM keyed AS k
)

-- Record-level consistency rules (contract section 8), shared by birth_event and quarantine.
SELECT
    d.*,
    -- G06: OEGest_R3 recode disagrees with OEGest_Comb (not re-reported when G05 already
    -- nulled an invalid OEGest_Comb)
    d.gestational_age_status <> 'invalid' AND coalesce(
        (d.oegest_r3_code = '1' AND d.gestational_age_weeks >= 37)
        OR (d.oegest_r3_code = '2' AND d.gestational_age_weeks < 37)
        OR ((d.oegest_r3_code IS NULL) <> (d.gestational_age_weeks IS NULL)),
        FALSE
    ) AS is_g06_ptb_recode_mismatch,
    -- G07: BWTR4 recode disagrees with DBWT (same exception for an invalid DBWT)
    d.birth_weight_status <> 'invalid' AND coalesce(d.bwtr4_code, '4') <> CASE
        WHEN d.birth_weight_g IS NULL THEN '4'
        WHEN d.birth_weight_g < 1500 THEN '1'
        WHEN d.birth_weight_g < 2500 THEN '2'
        ELSE '3'
    END AS is_g07_bw_recode_mismatch,
    -- G09: set order larger than plurality (DPLURAL 4 = quadruplet or more, so no upper bound)
    coalesce(d.plurality < 4 AND d.birth_order_in_set > d.plurality, FALSE)
        AS is_g09_set_order_over_plurality
FROM decoded AS d
