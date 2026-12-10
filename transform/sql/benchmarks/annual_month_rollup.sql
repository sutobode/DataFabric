-- Roll-up disjoint months inside one cohort, never AVG(rate) or SUM across cohorts.
WITH counts AS (
    SELECT data_year, SUM(n_births) AS n_births, SUM(n_preterm) AS n_preterm,
        SUM(n_known_ga) AS n_known_ga, SUM(n_missing_ga) AS n_missing_ga,
        SUM(n_lbw) AS n_lbw, SUM(n_known_bw) AS n_known_bw, SUM(n_missing_bw) AS n_missing_bw
    FROM ${trend}
    WHERE publication_id = '${trend_pub}' AND data_year BETWEEN 2021 AND 2024
        AND cohort_id = 'us_all_exploratory_v1'
    GROUP BY data_year
)
SELECT *, CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM counts ORDER BY data_year
