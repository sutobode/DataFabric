WITH expected AS (
    SELECT f.indicator_key, f.indicator_value, f.value_status
    FROM {{ ref('fact_country_indicator') }} AS f
    INNER JOIN {{ ref('dim_health_indicator') }} AS i USING (health_indicator_key)
    WHERE i.is_in_analytical_scope AND f.is_primary_source
),
actual AS (
    SELECT indicator_key, indicator_value, value_status
    FROM {{ ref('mart_country_health_trend') }}
)
SELECT COALESCE(e.indicator_key, a.indicator_key) AS indicator_key
FROM expected AS e
FULL OUTER JOIN actual AS a ON e.indicator_key = a.indicator_key
WHERE e.indicator_key IS NULL OR a.indicator_key IS NULL
    OR e.indicator_value IS DISTINCT FROM a.indicator_value
    OR e.value_status IS DISTINCT FROM a.value_status
