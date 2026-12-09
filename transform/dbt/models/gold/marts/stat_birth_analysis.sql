{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_stat_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

SELECT
    CAST('{{ var("mart_publication_id", "") }}' AS VARCHAR) AS publication_id,
    CAST('birth_analysis_0.1.0' AS VARCHAR) AS analysis_contract_version,
    CAST('{{ var("foundation_publication_id", "") }}' AS VARCHAR) AS foundation_publication_id,
    CAST({{ var('foundation_snapshots', {}).get('fact_birth_outcome', 0) }} AS BIGINT) AS foundation_snapshot_id,
    CAST('{{ "fixture" if var("mart_mode", "fixture") == "fixture" else "snapshot" }}' AS VARCHAR) AS input_kind,
    FALSE AS prediction_ready,
    CAST('UNVERIFIED_OPEN_M5' AS VARCHAR) AS prediction_timing_status,
    CAST('OPEN_M5' AS VARCHAR) AS split_policy_status,
    FALSE AS is_safe_for_public_serving,
    {% for field in stat_fields() %}f.{{ field }},{% endfor %}
    f.mother_age_status IN ('valid', 'imputed') AND f.mother_age_years IS NOT NULL AS is_mother_age_eligible,
    f.is_preterm IS NOT NULL AS is_preterm_observed,
    f.is_lbw IS NOT NULL AS is_lbw_observed
FROM {{ mart_input('fact_birth_outcome') }} AS f
WHERE f.publication_id = '{{ var("foundation_publication_id", "") }}'
    AND f.data_year = CAST('__STAT_YEAR__' AS INTEGER)
    AND SUBSTR(f.record_key, 1, 1) = '__STAT_PREFIX__'
