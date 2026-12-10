-- Select only total rows of the same exploratory cohort.
SELECT data_year, n_births, n_preterm, n_known_ga, n_missing_ga,
    n_lbw, n_known_bw, n_missing_bw,
    CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM ${annual}
WHERE publication_id = '${annual_pub}' AND data_year BETWEEN 2021 AND 2024
    AND cohort_id = 'us_all_exploratory_v1' AND stratum_type = 'all'
ORDER BY data_year
