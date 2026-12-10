-- Dice observed strata: year x cohort x exact source age values x status; no clinical age bins.
WITH counts AS (
    SELECT mother_age_years AS age_years, mother_age_status AS age_status,
        COUNT(*) AS n_births, COUNT_IF(is_preterm) AS n_preterm, COUNT(is_preterm) AS n_known_ga,
        COUNT(*) - COUNT(is_preterm) AS n_missing_ga,
        COUNT_IF(is_lbw) AS n_lbw, COUNT(is_lbw) AS n_known_bw,
        COUNT(*) - COUNT(is_lbw) AS n_missing_bw
    FROM ${fact}
    WHERE publication_id = '${fact_pub}' AND data_year = 2024 AND in_us_total AND is_singleton
        AND mother_age_years IN (30, 40) AND mother_age_status IN ('valid', 'imputed')
    GROUP BY 1, 2
)
SELECT *, CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM counts ORDER BY age_years, age_status
