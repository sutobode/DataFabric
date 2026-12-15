{#- Row reconciliation for country_indicator (like G01): every row of the latest Bronze
    version is in Silver, except WDI years without a value. Plus two published anchors
    (docs/sources: Viet Nam 2020 UNICEF LBW 6.3112 %, WHO PTB 8.59 %). -#}
WITH bronze AS (
    SELECT
        'who_gho' AS source_system,
        count(*) AS n
    FROM {{ source('bronze', 'who_gho__observations') }}
    WHERE
        _source_version = {{ latest_source_version('who_gho__observations') }}
    UNION ALL
    SELECT
        'unicef' AS source_system,
        count(*) AS n
    FROM {{ source('bronze', 'unicef__nutrition_observations') }}
    WHERE
        _source_version = {{ latest_source_version('unicef__nutrition_observations') }}
    UNION ALL
    SELECT
        'worldbank_wdi' AS source_system,
        count(*) AS n
    FROM {{ source('bronze', 'worldbank__wdi_observations') }} AS w
    WHERE
        w._source_version = {{ latest_source_version('worldbank__wdi_observations') }}
        AND w.value IS NOT NULL
),

silver AS (
    SELECT
        source_system,
        count(*) AS n
    FROM {{ ref('country_indicator') }}
    GROUP BY source_system
),

anchors AS (
    SELECT
        'anchor_vnm_2020_' || source_system AS source_system,
        CAST(count(*) AS BIGINT) AS n
    FROM {{ ref('country_indicator') }}
    WHERE
        country_iso3 = 'VNM' AND data_year = 2020
        AND (
            (
                source_system = 'unicef'
                AND indicator_code = 'lbw_prevalence_pct'
                AND abs(indicator_value - 6.3112) < 0.0001
            )
            OR (
                source_system = 'who_gho'
                AND indicator_code = 'ptb_rate_pct'
                AND abs(indicator_value - 8.59) < 0.01
            )
        )
    GROUP BY source_system
)

SELECT
    b.source_system,
    b.n AS bronze_rows,
    s.n AS silver_rows
FROM bronze AS b
LEFT JOIN silver AS s ON b.source_system = s.source_system
WHERE s.n IS DISTINCT FROM b.n
UNION ALL
SELECT
    e.k AS source_system,
    1 AS bronze_rows,
    coalesce(a.n, 0) AS silver_rows
FROM (VALUES ('anchor_vnm_2020_unicef'), ('anchor_vnm_2020_who_gho')) AS e (k)
LEFT JOIN anchors AS a ON e.k = a.source_system
WHERE coalesce(a.n, 0) <> 1
