{{ config(
    enabled=var('country_health_enabled', false),
    materialized='gold_country_candidate',
    schema=var('country_health_schema', 'gold_test_unconfigured'),
    tags=['country_health']
) }}

WITH selected AS (
    SELECT
        f.*,
        c.area_name AS dim_area_name,
        i.analytical_domain,
        LAG(f.data_year) OVER (
            PARTITION BY f.country_area_key, f.health_indicator_key
            ORDER BY f.data_year
        ) AS previous_observation_year,
        LAG(f.indicator_value) OVER (
            PARTITION BY f.country_area_key, f.health_indicator_key
            ORDER BY f.data_year
        ) AS previous_observation_value,
        LAG(f.value_status) OVER (
            PARTITION BY f.country_area_key, f.health_indicator_key
            ORDER BY f.data_year
        ) AS previous_observation_status
    FROM {{ ref('fact_country_indicator') }} AS f
    INNER JOIN {{ ref('dim_country_area') }} AS c
        ON f.country_area_key = c.country_area_key
    INNER JOIN {{ ref('dim_health_indicator') }} AS i
        ON f.health_indicator_key = i.health_indicator_key
    WHERE i.is_in_analytical_scope AND f.is_primary_source
)
SELECT
    indicator_key AS trend_key,
    indicator_key,
    country_area_key,
    health_indicator_key,
    source_system,
    source_indicator_code,
    indicator_code,
    analytical_domain,
    area_type,
    source_area_type,
    area_code,
    country_iso3,
    dim_area_name AS area_name,
    data_year,
    indicator_value,
    value_status,
    value_low,
    value_high,
    unit,
    estimate_type,
    is_primary_source,
    previous_observation_year,
    COALESCE(previous_observation_year = data_year - 1, FALSE) AS has_consecutive_previous_year,
    CASE
        WHEN value_status = 'valid'
            AND previous_observation_status = 'valid'
            AND previous_observation_year = data_year - 1
            THEN indicator_value - previous_observation_value
    END AS change_from_previous_year,
    silver_contract_version,
    source_relation,
    source_snapshot_id,
    ref_country_relation,
    ref_country_snapshot_id
FROM selected
