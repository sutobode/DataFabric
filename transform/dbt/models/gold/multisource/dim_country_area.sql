{{ config(
    enabled=var('country_health_enabled', false),
    materialized='gold_country_candidate',
    schema=var('country_health_schema', 'gold_test_unconfigured'),
    tags=['country_health']
) }}

WITH reference_countries AS (
    SELECT *
    FROM {{ country_health_input('ref__country') }}
    WHERE NOT is_aggregate
),
observed_countries AS (
    SELECT
        country_iso3,
        array_sort(array_distinct(array_agg(area_name))) AS source_area_names
    FROM {{ country_health_input('country_indicator') }}
    WHERE area_type = 'country' AND country_iso3 IS NOT NULL
    GROUP BY country_iso3
),
country_members (country_iso3) AS (
    SELECT iso3 FROM reference_countries
    UNION
    SELECT country_iso3 FROM observed_countries
),
countries AS (
    SELECT
        to_hex(sha256(to_utf8(concat('country|', m.country_iso3)))) AS country_area_key,
        'country' AS area_type,
        m.country_iso3,
        m.country_iso3 AS area_code,
        r.country_name AS area_name,
        COALESCE(o.source_area_names, CAST(ARRAY[] AS ARRAY(VARCHAR))) AS source_area_names,
        CAST(NULL AS VARCHAR) AS source_system,
        CAST(NULL AS VARCHAR) AS source_area_type,
        r.iso2,
        r.who_region_code,
        r.who_region,
        r.wb_region,
        r.wb_income_group,
        FALSE AS is_aggregate_area,
        CASE
            WHEN r.iso3 IS NULL THEN 'lakehouse.silver_030.country_indicator'
            ELSE 'lakehouse.silver_030.ref__country'
        END AS member_source,
        r.in_worldbank,
        r.in_who
    FROM country_members AS m
    LEFT JOIN reference_countries AS r ON m.country_iso3 = r.iso3
    LEFT JOIN observed_countries AS o ON m.country_iso3 = o.country_iso3
),
source_areas AS (
    SELECT DISTINCT
        to_hex(sha256(to_utf8(concat_ws(
            '|', 'area', source_system, area_type, source_area_type, area_code
        )))) AS country_area_key,
        area_type,
        CAST(NULL AS VARCHAR) AS country_iso3,
        area_code,
        area_name,
        ARRAY[area_name] AS source_area_names,
        source_system,
        source_area_type,
        CAST(NULL AS VARCHAR) AS iso2,
        CAST(NULL AS VARCHAR) AS who_region_code,
        CAST(NULL AS VARCHAR) AS who_region,
        CAST(NULL AS VARCHAR) AS wb_region,
        CAST(NULL AS VARCHAR) AS wb_income_group,
        TRUE AS is_aggregate_area,
        source_system AS member_source,
        CAST(NULL AS BOOLEAN) AS in_worldbank,
        CAST(NULL AS BOOLEAN) AS in_who
    FROM {{ country_health_input('country_indicator') }}
    WHERE area_type <> 'country'
)
SELECT
    *,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.country_indicator' AS country_indicator_relation,
    CAST(724860652191518143 AS BIGINT) AS country_indicator_snapshot_id,
    'lakehouse.silver_030.ref__country' AS ref_country_relation,
    CAST(3199521288385298021 AS BIGINT) AS ref_country_snapshot_id
FROM countries
UNION ALL
SELECT
    *,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.country_indicator' AS country_indicator_relation,
    CAST(724860652191518143 AS BIGINT) AS country_indicator_snapshot_id,
    'lakehouse.silver_030.ref__country' AS ref_country_relation,
    CAST(3199521288385298021 AS BIGINT) AS ref_country_snapshot_id
FROM source_areas
