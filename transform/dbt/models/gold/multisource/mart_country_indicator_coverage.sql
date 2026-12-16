{{ config(
    enabled=var('country_health_enabled', false),
    materialized='gold_country_candidate',
    schema=var('country_health_schema', 'gold_test_unconfigured'),
    tags=['country_health']
) }}

WITH coverage AS (
    SELECT
        source_system,
        source_indicator_code,
        indicator_code,
        area_type,
        source_area_type,
        COUNT(*) AS n_observations,
        COUNT_IF(value_status = 'valid') AS n_valid,
        COUNT_IF(value_status = 'unknown') AS n_unknown,
        COUNT_IF(value_status = 'invalid') AS n_invalid,
        COUNT_IF(is_primary_source) AS n_primary_source,
        COUNT(DISTINCT country_iso3) AS n_country_iso3,
        COUNT(DISTINCT data_year) AS n_years,
        MIN(data_year) AS first_year,
        MAX(data_year) AS last_year
    FROM {{ ref('fact_country_indicator') }}
    GROUP BY 1, 2, 3, 4, 5
),
lbw_overlap AS (
    SELECT
        COUNT(*) AS n_comparable_country_years,
        COUNT_IF(w.indicator_value <> u.indicator_value) AS n_different_values,
        COUNT_IF(w.indicator_value = u.indicator_value) AS n_equal_values,
        AVG(ABS(w.indicator_value - u.indicator_value)) AS mean_absolute_difference,
        MAX(ABS(w.indicator_value - u.indicator_value)) AS max_absolute_difference
    FROM {{ ref('fact_country_indicator') }} AS w
    INNER JOIN {{ ref('fact_country_indicator') }} AS u
        ON w.country_iso3 = u.country_iso3
        AND w.data_year = u.data_year
        AND w.indicator_code = u.indicator_code
    WHERE w.source_system = 'who_gho'
        AND w.source_indicator_code = 'LBW_PREVALENCE'
        AND u.source_system = 'unicef'
        AND u.source_indicator_code = 'NT_BW_LBW'
        AND w.area_type = 'country'
        AND u.area_type = 'country'
        AND w.unit = 'percent'
        AND u.unit = 'percent'
        AND w.estimate_type = 'modelled'
        AND u.estimate_type = 'modelled'
        AND w.value_status = 'valid'
        AND u.value_status = 'valid'
)
SELECT
    to_hex(sha256(to_utf8(concat_ws(
        '|', source_system, source_indicator_code, area_type, source_area_type
    )))) AS coverage_key,
    c.*,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN n_comparable_country_years
    END AS n_comparable_country_years,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN n_equal_values
    END AS n_equal_values,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN n_different_values
    END AS n_different_values,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN mean_absolute_difference
    END AS mean_absolute_difference,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN max_absolute_difference
    END AS max_absolute_difference,
    CASE
        WHEN area_type = 'country'
            AND (
                (source_system = 'who_gho' AND source_indicator_code = 'LBW_PREVALENCE')
                OR (source_system = 'unicef' AND source_indicator_code = 'NT_BW_LBW')
            )
            THEN 'Silver documents the WHO and UNICEF series as the same UNICEF-WHO joint estimates; percent, country ISO3, year, modelled'
    END AS overlap_comparison_basis,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.country_indicator' AS source_relation,
    CAST(724860652191518143 AS BIGINT) AS source_snapshot_id,
    'lakehouse.silver_030.ref__country' AS ref_country_relation,
    CAST(3199521288385298021 AS BIGINT) AS ref_country_snapshot_id
FROM coverage AS c
CROSS JOIN lbw_overlap
