{#- Gate G01 (docs/silver/contract.md section 8): for every processed year and file,
    rows in birth_event + records excluded in quarantine = rows in Bronze. -#}
{%- set years = var('data_years') | join(', ') -%}

WITH bronze AS (
    SELECT
        data_year,
        'us' AS source_file_kind,
        count(*) AS n_bronze
    FROM {{ source('bronze', 'nchs__natality_us') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
    UNION ALL
    SELECT
        data_year,
        'territories' AS source_file_kind,
        count(*) AS n_bronze
    FROM {{ source('bronze', 'nchs__natality_territories') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year
),

silver AS (
    SELECT
        data_year,
        source_file_kind,
        count(*) AS n_silver
    FROM {{ ref('birth_event') }}
    WHERE data_year IN ({{ years }})
    GROUP BY data_year, source_file_kind
),

excluded AS (
    SELECT
        data_year,
        source_file_kind,
        count(DISTINCT record_key) AS n_excluded
    FROM {{ ref('quarantine__birth_event') }}
    WHERE data_year IN ({{ years }}) AND action = 'excluded'
    GROUP BY data_year, source_file_kind
)

SELECT
    b.data_year,
    b.source_file_kind,
    b.n_bronze,
    coalesce(s.n_silver, 0) AS n_silver,
    coalesce(e.n_excluded, 0) AS n_excluded
FROM bronze AS b
LEFT JOIN silver AS s
    ON b.data_year = s.data_year AND b.source_file_kind = s.source_file_kind
LEFT JOIN excluded AS e
    ON b.data_year = e.data_year AND b.source_file_kind = e.source_file_kind
WHERE b.n_bronze <> coalesce(s.n_silver, 0) + coalesce(e.n_excluded, 0)
