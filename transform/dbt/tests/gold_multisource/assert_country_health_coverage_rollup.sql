WITH expected AS (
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
actual AS (
    SELECT
        source_system,
        source_indicator_code,
        indicator_code,
        area_type,
        source_area_type,
        n_observations,
        n_valid,
        n_unknown,
        n_invalid,
        n_primary_source,
        n_country_iso3,
        n_years,
        first_year,
        last_year
    FROM {{ ref('mart_country_indicator_coverage') }}
)
SELECT COALESCE(e.source_system, a.source_system) AS source_system
FROM expected AS e
FULL OUTER JOIN actual AS a
    ON e.source_system = a.source_system
    AND e.source_indicator_code = a.source_indicator_code
    AND e.indicator_code = a.indicator_code
    AND e.area_type = a.area_type
    AND e.source_area_type = a.source_area_type
WHERE e.source_system IS NULL OR a.source_system IS NULL
    OR e.n_observations IS DISTINCT FROM a.n_observations
    OR e.n_valid IS DISTINCT FROM a.n_valid
    OR e.n_unknown IS DISTINCT FROM a.n_unknown
    OR e.n_invalid IS DISTINCT FROM a.n_invalid
    OR e.n_primary_source IS DISTINCT FROM a.n_primary_source
    OR e.n_country_iso3 IS DISTINCT FROM a.n_country_iso3
    OR e.n_years IS DISTINCT FROM a.n_years
    OR e.first_year IS DISTINCT FROM a.first_year
    OR e.last_year IS DISTINCT FROM a.last_year
