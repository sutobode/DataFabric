{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

SELECT
    CAST('{{ var("infant_mortality_schema") }}' AS VARCHAR) AS publication_id,
    s.*,
    {{ infant_death_age_key("COALESCE(s.age_at_death_group, 'unknown')") }} AS death_age_group_key,
    {{ infant_cause_key("COALESCE(s.cause_recode_130, 'unknown')") }} AS infant_cause_group_key,
    CAST(1 AS BIGINT) AS observed_death_count,
    s.sample_weight AS weighted_period_death_estimate,
    s.sample_weight IS DISTINCT FROM 1.0 AS is_weight_adjusted,
    CAST('period_linked_numerator' AS VARCHAR) AS mortality_methodology,
    CAST('linked_record' AS VARCHAR) AS linkage_status,
    CAST('lakehouse.silver_030.infant_outcome' AS VARCHAR) AS source_relation,
    CAST(4894865713247272759 AS BIGINT) AS source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM {{ infant_mortality_input('infant_outcome') }} AS s
