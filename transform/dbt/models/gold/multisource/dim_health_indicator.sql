{{ config(
    enabled=var('country_health_enabled', false),
    materialized='gold_country_candidate',
    schema=var('country_health_schema', 'gold_test_unconfigured'),
    tags=['country_health']
) }}

WITH source_indicators AS (
    SELECT DISTINCT
        source_system,
        source_indicator_code,
        indicator_code,
        indicator_name,
        unit AS silver_unit,
        estimate_type,
        is_primary_source
    FROM {{ country_health_input('country_indicator') }}
),
classified AS (
    SELECT
        to_hex(sha256(to_utf8(concat_ws(
            '|', source_system, source_indicator_code
        )))) AS health_indicator_key,
        source_system,
        source_indicator_code,
        indicator_code,
        indicator_name,
        silver_unit,
        CASE
            WHEN source_system = 'who_gho'
                AND source_indicator_code IN ('PRETERMBIRTH_RATE', 'PRETERMBIRTH_NUMBER')
                THEN 'perinatal_outcome'
            WHEN source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW'
                THEN 'perinatal_outcome'
            WHEN source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE'
                THEN 'perinatal_outcome'
            WHEN source_system = 'worldbank_wdi'
                AND source_indicator_code IN (
                    'SH.ANM.ALLW.ZS', 'SH.PRG.ANEM', 'SH.STA.ANVC.ZS',
                    'SH.STA.BRTC.ZS', 'SH.STA.MMRT'
                )
                THEN 'maternal_health'
            WHEN source_system = 'worldbank_wdi' AND source_indicator_code = 'SP.ADO.TFRT'
                THEN 'reproductive_health'
            WHEN source_system = 'worldbank_wdi'
                AND source_indicator_code IN (
                    'SH.DYN.MORT', 'SH.DYN.NMRT', 'SP.DYN.IMRT.IN'
                )
                THEN 'child_survival'
            ELSE 'context_indicator'
        END AS analytical_domain,
        estimate_type,
        is_primary_source
    FROM source_indicators
)
SELECT
    *,
    analytical_domain <> 'context_indicator' AS is_in_analytical_scope,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.country_indicator' AS country_indicator_relation,
    CAST(724860652191518143 AS BIGINT) AS country_indicator_snapshot_id
FROM classified
