SELECT education_code, education_status, is_education_eligible,
    n_births, n_preterm, n_known_ga, n_missing_ga, n_lbw, n_known_bw, n_missing_bw,
    is_structural_zero,
    CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM ${annual}
WHERE publication_id = '${annual_pub}' AND data_year = 2024
    AND cohort_id = 'us_resident_exploratory_v1' AND stratum_type = 'education'
ORDER BY education_status, education_code, is_education_eligible
