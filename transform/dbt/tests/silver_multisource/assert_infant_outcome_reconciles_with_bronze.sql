{#- infant_outcome keeps every numerator row (per year and file), and the 2024 US period
    weighted deaths match the User Guide (19,836 linked + 250 unlinked = 20,081 weighted,
    docs/sources/nchs_linked.md section 4). -#}
WITH bronze AS (
    SELECT
        data_year,
        'us' AS kind,
        count(*) AS n
    FROM {{ source('bronze', 'nchs__linked_num_us') }}
    GROUP BY data_year
    UNION ALL
    SELECT
        data_year,
        'territories' AS kind,
        count(*) AS n
    FROM {{ source('bronze', 'nchs__linked_num_territories') }}
    GROUP BY data_year
),

silver AS (
    SELECT
        data_year,
        source_file_kind AS kind,
        count(*) AS n
    FROM {{ ref('infant_outcome') }}
    GROUP BY data_year, source_file_kind
),

weighted AS (
    SELECT round(sum(sample_weight)) AS w
    FROM {{ ref('infant_outcome') }}
    WHERE data_year = 2024 AND source_file_kind = 'us'
)

SELECT
    'rows' AS check_name,
    b.data_year,
    b.kind,
    b.n AS expected,
    s.n AS actual
FROM bronze AS b
LEFT JOIN silver AS s ON b.data_year = s.data_year AND b.kind = s.kind
WHERE s.n IS DISTINCT FROM b.n
UNION ALL
SELECT
    'weighted_deaths_2024_us' AS check_name,
    2024 AS data_year,
    'us' AS kind,
    20081 AS expected,
    CAST(w AS BIGINT) AS actual
FROM weighted
WHERE abs(w - 20081) > 1
