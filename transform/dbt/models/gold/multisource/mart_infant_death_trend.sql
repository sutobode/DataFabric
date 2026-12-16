{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

SELECT
    to_hex(sha256(to_utf8(concat_ws('|', 'infant_death_trend', CAST(data_year AS VARCHAR),
        {{ infant_population_scope('f') }})))) AS infant_death_trend_key,
    CAST('{{ var("infant_mortality_schema") }}' AS VARCHAR) AS publication_id,
    data_year,
    {{ infant_population_scope('f') }} AS population_scope,
    source_file_kind,
    geo_scope,
    COUNT(*) AS observed_linked_deaths,
    SUM(weighted_period_death_estimate) AS weighted_period_death_estimate,
    SUM(weighted_period_death_estimate) - COUNT(*) AS weight_adjustment_amount,
    COUNT_IF(is_weight_adjusted) AS n_weight_adjusted_records,
    COUNT_IF(age_at_death_group IN ('early_neonatal', 'late_neonatal')) AS observed_neonatal_deaths,
    SUM(IF(age_at_death_group IN ('early_neonatal', 'late_neonatal'), weighted_period_death_estimate, 0))
        AS weighted_neonatal_death_estimate,
    COUNT_IF(age_at_death_group = 'postneonatal') AS observed_postneonatal_deaths,
    SUM(IF(age_at_death_group = 'postneonatal', weighted_period_death_estimate, 0))
        AS weighted_postneonatal_death_estimate,
    COUNT_IF(age_at_death_status <> 'valid') AS n_unknown_death_age,
    COUNT_IF(underlying_cause_icd10 IS NULL) AS n_unknown_underlying_cause,
    COUNT_IF(cause_recode_130 IS NULL) AS n_unknown_cause_recode,
    CAST('observed linked records and RECWT period estimate; not a birth cohort' AS VARCHAR)
        AS measure_definition,
    CAST(4894865713247272759 AS BIGINT) AS source_snapshot_id,
    CAST(NULL AS INTEGER) AS suppression_threshold,
    CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving
FROM {{ ref('fact_infant_death') }} AS f
GROUP BY data_year, {{ infant_population_scope('f') }}, source_file_kind, geo_scope
