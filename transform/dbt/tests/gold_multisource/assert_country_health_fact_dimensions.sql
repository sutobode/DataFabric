SELECT f.indicator_key
FROM {{ ref('fact_country_indicator') }} AS f
LEFT JOIN {{ ref('dim_country_area') }} AS c
    ON f.country_area_key = c.country_area_key
LEFT JOIN {{ ref('dim_health_indicator') }} AS i
    ON f.health_indicator_key = i.health_indicator_key
WHERE c.country_area_key IS NULL
    OR i.health_indicator_key IS NULL
    OR i.source_system IS DISTINCT FROM f.source_system
    OR i.source_indicator_code IS DISTINCT FROM f.source_indicator_code
    OR i.indicator_code IS DISTINCT FROM f.indicator_code
    OR c.area_type IS DISTINCT FROM f.area_type
    OR c.area_code IS DISTINCT FROM f.area_code
    OR c.country_iso3 IS DISTINCT FROM f.country_iso3
    OR f.silver_contract_version <> '0.3.0'
    OR f.source_relation <> 'lakehouse.silver_030.country_indicator'
    OR f.source_snapshot_id <> 724860652191518143
    OR f.ref_country_relation <> 'lakehouse.silver_030.ref__country'
    OR f.ref_country_snapshot_id <> 3199521288385298021
