WITH source_rows AS (
    SELECT data_year, source_file_kind, COUNT(*) AS n, SUM(sample_weight) AS weighted
    FROM {{ infant_mortality_input('infant_outcome') }} GROUP BY 1, 2
), fact_rows AS (
    SELECT data_year, source_file_kind, COUNT(*) AS n,
        SUM(weighted_period_death_estimate) AS weighted
    FROM {{ ref('fact_infant_death') }} GROUP BY 1, 2
)
SELECT * FROM source_rows FULL JOIN fact_rows USING (data_year, source_file_kind)
WHERE source_rows.n IS DISTINCT FROM fact_rows.n
   OR abs(source_rows.weighted - fact_rows.weighted) > 1e-9
