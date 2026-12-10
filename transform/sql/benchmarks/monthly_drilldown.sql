-- Drill-down and slice, internal only. NULL suppression is not FALSE/zero.
SELECT data_year, birth_month, n_births, n_preterm, n_known_ga, n_missing_ga,
    n_lbw, n_known_bw, n_missing_bw, ptb_pct, lbw_pct, is_structural_zero,
    suppression_threshold, is_suppressed, is_safe_for_public_serving
FROM ${trend}
WHERE publication_id = '${trend_pub}' AND data_year = 2024 AND cohort_id = 'us_all_exploratory_v1'
ORDER BY birth_month
