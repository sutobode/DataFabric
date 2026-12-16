{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

SELECT
    {{ infant_cause_key('cause_recode_130') }} AS infant_cause_group_key,
    cause_recode_130,
    COUNT(*) AS observed_linked_deaths,
    COUNT(DISTINCT underlying_cause_icd10) AS n_underlying_icd10_codes,
    CAST(NULL AS VARCHAR) AS cause_label,
    CAST('label_not_available_in_local_contract' AS VARCHAR) AS label_status,
    CAST('NCHS_UCODR130' AS VARCHAR) AS classification_source,
    CAST('lakehouse.silver_030.infant_outcome' AS VARCHAR) AS source_relation,
    CAST(4894865713247272759 AS BIGINT) AS source_snapshot_id
FROM {{ infant_mortality_input('infant_outcome') }}
GROUP BY cause_recode_130
