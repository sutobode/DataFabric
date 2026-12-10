-- Only Gold cohort completeness; do not mix upstream historical runs/whole-file denominators.
SELECT data_year, metric_id, numerator, denominator, metric_value, unit, status,
    suppression_threshold, is_suppressed, is_safe_for_public_serving
FROM ${dq}
WHERE publication_id = '${dq_pub}' AND source_layer = 'gold'
    AND metric_family = 'analytical_completeness' AND scope_id = 'us_all_exploratory_v1'
    AND data_year BETWEEN 2021 AND 2024 AND metric_id IN (
        'gold.missing_pct.is_preterm', 'gold.missing_pct.is_lbw',
        'gold.education_eligible_pct', 'gold.education_retained_ineligible_pct'
    )
ORDER BY data_year, metric_id
