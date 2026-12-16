{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

WITH numerator_categories AS (
    SELECT f.*, x.rate_type, x.category_code
    FROM {{ ref('fact_infant_death') }} AS f
    CROSS JOIN UNNEST(ARRAY[
        ROW('infant_total', 'all'),
        ROW('death_age_group', COALESCE(f.age_at_death_group, 'unknown')),
        ROW('preterm_status', CASE WHEN f.is_preterm THEN 'preterm'
            WHEN f.is_preterm = FALSE THEN 'term' ELSE 'unknown' END),
        ROW('lbw_status', CASE WHEN f.is_lbw THEN 'lbw'
            WHEN f.is_lbw = FALSE THEN 'not_lbw' ELSE 'unknown' END)
    ]) AS x(rate_type, category_code)
    WHERE f.in_us_total
), numerators AS (
    SELECT data_year, rate_type, category_code,
        COUNT(*) AS observed_linked_deaths,
        SUM(weighted_period_death_estimate) AS weighted_period_death_estimate
    FROM numerator_categories GROUP BY 1, 2, 3
), denominator_categories AS (
    SELECT b.data_year, x.rate_type, x.category_code
    FROM {{ infant_mortality_input('foundation_fact') }} AS b
    CROSS JOIN UNNEST(ARRAY[
        ROW('infant_total', 'all'),
        ROW('death_age_group', 'early_neonatal'),
        ROW('death_age_group', 'late_neonatal'),
        ROW('death_age_group', 'postneonatal'),
        ROW('preterm_status', CASE WHEN b.is_preterm THEN 'preterm'
            WHEN b.is_preterm = FALSE THEN 'term' ELSE 'unknown' END),
        ROW('lbw_status', CASE WHEN b.is_lbw THEN 'lbw'
            WHEN b.is_lbw = FALSE THEN 'not_lbw' ELSE 'unknown' END)
    ]) AS x(rate_type, category_code)
    WHERE b.in_us_total AND b.data_year IN (2023, 2024)
), denominators AS (
    SELECT data_year, rate_type, category_code, COUNT(*) AS live_birth_denominator
    FROM denominator_categories GROUP BY 1, 2, 3
)
SELECT
    to_hex(sha256(to_utf8(concat_ws('|', 'infant_mortality_rate',
        CAST(data_year AS VARCHAR), rate_type, category_code)))) AS infant_mortality_rate_key,
    CAST('{{ var("infant_mortality_schema") }}' AS VARCHAR) AS publication_id,
    data_year,
    CAST('US_PERIOD' AS VARCHAR) AS population_scope,
    rate_type,
    category_code,
    n.observed_linked_deaths,
    n.weighted_period_death_estimate,
    d.live_birth_denominator,
    CAST(n.observed_linked_deaths AS DOUBLE) * 1000 / d.live_birth_denominator
        AS observed_linked_deaths_per_1000,
    n.weighted_period_death_estimate * 1000 / d.live_birth_denominator
        AS mortality_rate_per_1000,
    CAST('weighted_period_estimate_recwt' AS VARCHAR) AS numerator_method,
    CAST('natality_live_births_same_calendar_year' AS VARCHAR) AS denominator_method,
    CAST('verified_us_period_aggregate' AS VARCHAR) AS denominator_compatibility_status,
    CAST('period_not_birth_cohort' AS VARCHAR) AS mortality_methodology,
    CAST(4894865713247272759 AS BIGINT) AS infant_outcome_snapshot_id,
    CAST(1590019405525355981 AS BIGINT) AS natality_fact_snapshot_id,
    CAST(NULL AS INTEGER) AS suppression_threshold,
    CAST(NULL AS BOOLEAN) AS is_suppressed,
    FALSE AS is_safe_for_public_serving
FROM denominators AS d
INNER JOIN numerators AS n USING (data_year, rate_type, category_code)
