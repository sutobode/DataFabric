{#- silver.ref__country: one row per ISO3 country or WDI aggregate, with WHO region and World
    Bank region / income group (latest _source_version of each Bronze list). Used to label and
    group silver.country_indicator. -#}
{{ config(materialized='table') }}

WITH wb AS (
    SELECT
        trim(id) AS iso3,
        trim(iso2code) AS iso2,
        trim(name) AS name,
        nullif(trim(region__value), '') AS wb_region,
        nullif(trim(incomelevel__id), '') AS wb_income_group,
        trim(region__value) = 'Aggregates' AS is_aggregate
    FROM {{ source('bronze', 'worldbank__countries') }}
    WHERE _source_version = {{ latest_source_version('worldbank__countries') }}
),

who AS (
    SELECT
        trim(code) AS iso3,
        trim(title) AS name,
        nullif(trim(parentcode), '') AS who_region_code,
        nullif(trim(parenttitle), '') AS who_region
    FROM {{ source('bronze', 'who_gho__countries') }}
    WHERE _source_version = {{ latest_source_version('who_gho__countries') }}
)

SELECT
    coalesce(wb.iso3, who.iso3) AS iso3,
    wb.iso2,
    coalesce(who.name, wb.name) AS country_name,
    who.who_region_code,
    who.who_region,
    IF(wb.is_aggregate, NULL, wb.wb_region) AS wb_region,
    IF(wb.is_aggregate OR wb.wb_income_group = 'NA', NULL, wb.wb_income_group) AS wb_income_group,
    coalesce(wb.is_aggregate, FALSE) AS is_aggregate,
    wb.iso3 IS NOT NULL AS in_worldbank,
    who.iso3 IS NOT NULL AS in_who,
    '{{ var("silver_contract_version") }}' AS silver_contract_version
FROM wb
FULL OUTER JOIN who ON wb.iso3 = who.iso3
