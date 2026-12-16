{{ config(
    enabled=var('country_health_enabled', false),
    materialized='gold_country_candidate',
    schema=var('country_health_schema', 'gold_test_unconfigured'),
    tags=['country_health']
) }}

WITH source_rows AS (
    SELECT
        *,
        CASE
            WHEN area_type = 'country'
                THEN to_hex(sha256(to_utf8(concat('country|', country_iso3))))
            ELSE to_hex(sha256(to_utf8(concat_ws(
                '|', 'area', source_system, area_type, source_area_type, area_code
            ))))
        END AS derived_country_area_key,
        to_hex(sha256(to_utf8(concat_ws(
            '|', source_system, source_indicator_code
        )))) AS derived_health_indicator_key
    FROM {{ country_health_input('country_indicator') }}
)
SELECT
    s.indicator_key,
    c.country_area_key,
    i.health_indicator_key,
    s.source_system,
    s.source_indicator_code,
    s.indicator_code,
    s.indicator_name,
    s.area_type,
    s.source_area_type,
    s.area_code,
    s.country_iso3,
    s.area_name,
    s.data_year,
    s.indicator_value,
    s.value_status,
    s.value_low,
    s.value_high,
    s.unit,
    s.estimate_type,
    s.is_primary_source,
    s.notes,
    s._source_version,
    s._source_file,
    s._batch_id,
    s.silver_contract_version,
    s._silver_loaded_at,
    'lakehouse.silver_030.country_indicator' AS source_relation,
    CAST(724860652191518143 AS BIGINT) AS source_snapshot_id,
    'lakehouse.silver_030.ref__country' AS ref_country_relation,
    CAST(3199521288385298021 AS BIGINT) AS ref_country_snapshot_id
FROM source_rows AS s
INNER JOIN {{ ref('dim_country_area') }} AS c
    ON s.derived_country_area_key = c.country_area_key
INNER JOIN {{ ref('dim_health_indicator') }} AS i
    ON s.derived_health_indicator_key = i.health_indicator_key
