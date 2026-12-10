-- Internal exploratory US cohort; no publication or business approval implied.
WITH counts AS (
    SELECT data_year, COUNT(*) AS n_births,
        COUNT_IF(is_preterm) AS n_preterm, COUNT(is_preterm) AS n_known_ga,
        COUNT(*) - COUNT(is_preterm) AS n_missing_ga,
        COUNT_IF(is_lbw) AS n_lbw, COUNT(is_lbw) AS n_known_bw,
        COUNT(*) - COUNT(is_lbw) AS n_missing_bw
    FROM ${fact}
    WHERE publication_id = '${fact_pub}' AND data_year BETWEEN 2021 AND 2024 AND in_us_total
    GROUP BY data_year
)
SELECT *, CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM counts ORDER BY data_year
