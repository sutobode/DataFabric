-- n_births > 0 deliberately matches Foundation GROUP BY's observed-only cells.
SELECT CAST(factor_value AS INTEGER) AS age_years, factor_status AS age_status,
    n_births, n_preterm, n_known_ga, n_missing_ga, n_lbw, n_known_bw, n_missing_bw,
    CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM ${maternal}
WHERE publication_id = '${maternal_pub}' AND data_year = 2024
    AND cohort_id = 'us_singleton_exploratory_v1' AND factor_name = 'mother_age_years'
    AND stratum_type = 'factor_value' AND is_factor_eligible
    AND factor_value IN ('30', '40') AND factor_status IN ('valid', 'imputed') AND n_births > 0
ORDER BY age_years, age_status
