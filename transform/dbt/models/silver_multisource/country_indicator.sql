{#- silver.country_indicator: country / region / world indicators from WHO GHO, UNICEF and
    World Bank WDI in one long table (docs/silver/multisource.md, contract 0.3.0 section 5.6).
    Grain: one row = source x source indicator x area (type + code) x year, latest
    _source_version of each Bronze table only (every version is a full snapshot).
    Values are model-based national estimates, never microdata. -#}
{{ config(materialized='table') }}

WITH who_latest AS (
    SELECT o.*
    FROM {{ source('bronze', 'who_gho__observations') }} AS o
    WHERE o._source_version = {{ latest_source_version('who_gho__observations') }}
),

who_countries AS (
    SELECT
        trim(code) AS code,
        trim(title) AS title
    FROM {{ source('bronze', 'who_gho__countries') }}
    WHERE _source_version = {{ latest_source_version('who_gho__countries') }}
),

who AS (
    SELECT
        'who_gho' AS source_system,
        trim(o.indicatorcode) AS source_indicator_code,
        CASE trim(o.indicatorcode)
            WHEN 'PRETERMBIRTH_RATE' THEN 'ptb_rate_pct'
            WHEN 'PRETERMBIRTH_NUMBER' THEN 'ptb_births'
            WHEN 'LBW_PREVALENCE' THEN 'lbw_prevalence_pct'
        END AS indicator_code,
        CASE trim(o.indicatorcode)
            WHEN 'PRETERMBIRTH_RATE' THEN 'Preterm birth rate (per 100 live births)'
            WHEN 'PRETERMBIRTH_NUMBER' THEN 'Number of preterm births'
            WHEN 'LBW_PREVALENCE' THEN 'Low birthweight prevalence (%)'
        END AS indicator_name,
        CASE trim(o.spatialdimtype)
            WHEN 'COUNTRY' THEN 'country'
            WHEN 'GLOBAL' THEN 'world'
            WHEN 'WORLDBANKINCOMEGROUP' THEN 'income_group'
            ELSE 'region'
        END AS area_type,
        trim(o.spatialdimtype) AS source_area_type,
        trim(o.spatialdim) AS area_code,
        coalesce(c.title, trim(o.spatialdim)) AS area_name,
        try_cast(trim(o.timedim) AS INTEGER) AS data_year,
        trim(o.numericvalue) AS raw_value,
        try_cast(trim(o.numericvalue) AS DOUBLE) AS indicator_value,
        try_cast(trim(o.low) AS DOUBLE) AS value_low,
        try_cast(trim(o.high) AS DOUBLE) AS value_high,
        IF(trim(o.indicatorcode) = 'PRETERMBIRTH_NUMBER', 'births', 'percent') AS unit,
        'modelled' AS estimate_type,
        -- WHO LBW_PREVALENCE and UNICEF NT_BW_LBW are the same joint estimates (UNICEF keeps
        -- 4 decimals and the bounds), so UNICEF is the primary LBW series
        trim(o.indicatorcode) <> 'LBW_PREVALENCE' AS is_primary_source,
        nullif(trim(o.comments), '') AS notes,
        o._source_version,
        o._source_file,
        o._batch_id
    FROM who_latest AS o
    LEFT JOIN who_countries AS c
        ON trim(o.spatialdimtype) = 'COUNTRY' AND trim(o.spatialdim) = c.code
),

unicef AS (
    SELECT
        'unicef' AS source_system,
        trim(u.indicator) AS source_indicator_code,
        'lbw_prevalence_pct' AS indicator_code,
        'Low birthweight prevalence (%)' AS indicator_name,
        CASE trim(u.reporting_lvl) WHEN 'C' THEN 'country' WHEN 'G' THEN 'world' ELSE 'region' END
            AS area_type,
        trim(u.reporting_lvl) AS source_area_type,
        trim(u.ref_area) AS area_code,
        trim(u.ref_area__label) AS area_name,
        try_cast(trim(u.time_period) AS INTEGER) AS data_year,
        trim(u.obs_value) AS raw_value,
        try_cast(nullif(trim(u.obs_value), '') AS DOUBLE) AS indicator_value,
        try_cast(nullif(trim(u.lower_bound), '') AS DOUBLE) AS value_low,
        try_cast(nullif(trim(u.upper_bound), '') AS DOUBLE) AS value_high,
        IF(trim(u.unit_measure) = 'PCNT', 'percent', lower(trim(u.unit_measure))) AS unit,
        'modelled' AS estimate_type,
        TRUE AS is_primary_source,
        nullif(concat_ws(
            ' | ',
            nullif(trim(u.series_footnote), ''), nullif(trim(u.obs_footnote), '')
        ), '') AS notes,
        u._source_version,
        u._source_file,
        u._batch_id
    FROM {{ source('bronze', 'unicef__nutrition_observations') }} AS u
    WHERE u._source_version = {{ latest_source_version('unicef__nutrition_observations') }}
),

wb_countries AS (
    SELECT
        trim(id) AS iso3,
        trim(iso2code) AS iso2,
        trim(name) AS name,
        trim(region__value) = 'Aggregates' AS is_aggregate
    FROM {{ source('bronze', 'worldbank__countries') }}
    WHERE _source_version = {{ latest_source_version('worldbank__countries') }}
),

wb_indicators AS (
    SELECT
        trim(id) AS id,
        trim(name) AS name
    FROM {{ source('bronze', 'worldbank__indicators') }}
    WHERE _source_version = {{ latest_source_version('worldbank__indicators') }}
),

worldbank AS (
    SELECT
        'worldbank_wdi' AS source_system,
        trim(w.indicator__id) AS source_indicator_code,
        lower(replace(trim(w.indicator__id), '.', '_')) AS indicator_code,
        coalesce(i.name, trim(w.indicator__value)) AS indicator_name,
        CASE
            WHEN c.is_aggregate IS DISTINCT FROM FALSE AND trim(w.country__id) = '1W' THEN 'world'
            WHEN c.is_aggregate IS DISTINCT FROM FALSE THEN 'region'
            ELSE 'country'
        END AS area_type,
        IF(c.is_aggregate IS DISTINCT FROM FALSE, 'Aggregates', 'Country') AS source_area_type,
        coalesce(nullif(trim(w.countryiso3code), ''), trim(w.country__id)) AS area_code,
        trim(w.country__value) AS area_name,
        try_cast(trim(w.date) AS INTEGER) AS data_year,
        trim(w.value) AS raw_value,
        try_cast(trim(w.value) AS DOUBLE) AS indicator_value,
        CAST(NULL AS DOUBLE) AS value_low,
        CAST(NULL AS DOUBLE) AS value_high,
        CAST(NULL AS VARCHAR) AS unit,  -- unit is part of indicator_name in WDI
        'source_series' AS estimate_type,
        TRUE AS is_primary_source,
        CAST(NULL AS VARCHAR) AS notes,
        w._source_version,
        w._source_file,
        w._batch_id
    FROM {{ source('bronze', 'worldbank__wdi_observations') }} AS w
    LEFT JOIN wb_countries AS c ON trim(w.country__id) = c.iso2
    LEFT JOIN wb_indicators AS i ON trim(w.indicator__id) = i.id
    WHERE
        w._source_version = {{ latest_source_version('worldbank__wdi_observations') }}
        -- a WDI row without value is a year with no data, not an observation
        AND w.value IS NOT NULL
),

unioned AS (
    SELECT * FROM who
    UNION ALL
    SELECT * FROM unicef
    UNION ALL
    SELECT * FROM worldbank
)

SELECT
    to_hex(sha256(to_utf8(concat_ws(
        '|',
        source_system,
        source_indicator_code,
        source_area_type,
        area_code,
        CAST(data_year AS VARCHAR)
    )))) AS indicator_key,
    source_system,
    source_indicator_code,
    indicator_code,
    indicator_name,
    area_type,
    source_area_type,
    area_code,
    IF(area_type = 'country', area_code) AS country_iso3,
    area_name,
    data_year,
    indicator_value,
    CASE
        WHEN raw_value IS NULL OR raw_value = '' THEN 'unknown'
        WHEN indicator_value IS NULL THEN 'invalid'
        WHEN unit = 'percent' AND NOT indicator_value BETWEEN 0 AND 100 THEN 'invalid'
        ELSE 'valid'
    END AS value_status,
    value_low,
    value_high,
    unit,
    estimate_type,
    is_primary_source,
    notes,
    _source_version,
    _source_file,
    _batch_id,
    '{{ var("silver_contract_version") }}' AS silver_contract_version,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
FROM unioned
