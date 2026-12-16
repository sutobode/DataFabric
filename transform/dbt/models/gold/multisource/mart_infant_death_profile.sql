{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

WITH categories AS (
    SELECT f.*, x.profile_type, x.category_code, x.category_status
    FROM {{ ref('fact_infant_death') }} AS f
    CROSS JOIN UNNEST(ARRAY[
        ROW('death_age_group', COALESCE(f.age_at_death_group, 'unknown'), f.age_at_death_status),
        ROW('gestational_age_category', COALESCE(f.gestational_age_category, 'unknown'), f.gestational_age_status),
        ROW('birth_weight_group', CASE
            WHEN f.is_elbw THEN 'elbw_lt_1000g'
            WHEN f.is_vlbw THEN 'vlbw_1000_1499g'
            WHEN f.is_lbw THEN 'lbw_1500_2499g'
            WHEN f.is_lbw = FALSE THEN 'not_lbw'
            ELSE 'unknown' END, f.birth_weight_status),
        ROW('infant_sex', COALESCE(f.infant_sex, 'unknown'),
            IF(f.infant_sex IS NULL, 'unknown', 'valid')),
        ROW('plurality', COALESCE(CAST(f.plurality AS VARCHAR), 'unknown'),
            IF(f.plurality IS NULL, 'unknown', 'valid')),
        ROW('residence_status', COALESCE(f.residence_status, 'unknown'),
            IF(f.residence_status IS NULL, 'unknown', 'valid')),
        ROW('cause_recode_130', COALESCE(f.cause_recode_130, 'unknown'),
            IF(f.cause_recode_130 IS NULL, 'unknown', 'valid'))
    ]) AS x(profile_type, category_code, category_status)
), aggregated AS (
    SELECT data_year, {{ infant_population_scope('c') }} AS population_scope,
        profile_type, category_code, category_status,
        COUNT(*) AS observed_linked_deaths,
        SUM(weighted_period_death_estimate) AS weighted_period_death_estimate,
        COUNT_IF(is_weight_adjusted) AS n_weight_adjusted_records,
        COUNT_IF(CARDINALITY(quality_flags) > 0) AS n_quality_flagged_records
    FROM categories AS c
    GROUP BY 1, 2, 3, 4, 5
)
SELECT
    to_hex(sha256(to_utf8(concat_ws('|', 'infant_death_profile', CAST(data_year AS VARCHAR),
        population_scope, profile_type, category_code, category_status)))) AS infant_death_profile_key,
    CAST('{{ var("infant_mortality_schema") }}' AS VARCHAR) AS publication_id,
    aggregated.*,
    CAST(observed_linked_deaths AS DOUBLE) * 100
        / SUM(observed_linked_deaths) OVER profile_scope AS observed_share_pct,
    weighted_period_death_estimate * 100
        / SUM(weighted_period_death_estimate) OVER profile_scope AS weighted_share_pct,
    CAST('mutually_exclusive_within_profile_type' AS VARCHAR) AS aggregation_rule,
    CAST(4894865713247272759 AS BIGINT) AS source_snapshot_id,
    CAST(NULL AS INTEGER) AS suppression_threshold,
    CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving
FROM aggregated
WINDOW profile_scope AS (PARTITION BY data_year, population_scope, profile_type)
