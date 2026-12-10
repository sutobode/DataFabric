-- Slice 2024 + resident cohort; preserve the dimension spine and ineligible status groups.
WITH categories AS (
    SELECT DISTINCT CASE WHEN is_education_eligible THEN education_code END AS education_code,
        education_status, is_education_eligible
    FROM ${education}
    WHERE publication_id = '${education_pub}' AND data_year = 2024
), counts AS (
    SELECT CASE WHEN is_education_eligible THEN mother_education END AS education_code,
        mother_education_status AS education_status, is_education_eligible,
        COUNT(*) AS n_births, COUNT_IF(is_preterm) AS n_preterm, COUNT(is_preterm) AS n_known_ga,
        COUNT(*) - COUNT(is_preterm) AS n_missing_ga,
        COUNT_IF(is_lbw) AS n_lbw, COUNT(is_lbw) AS n_known_bw,
        COUNT(*) - COUNT(is_lbw) AS n_missing_bw
    FROM ${fact}
    WHERE publication_id = '${fact_pub}' AND data_year = 2024 AND in_us_total AND in_cohort_resident
    GROUP BY 1, 2, 3
), filled AS (
    SELECT d.education_code, d.education_status, d.is_education_eligible,
        COALESCE(c.n_births, CAST(0 AS BIGINT)) AS n_births,
        COALESCE(c.n_preterm, CAST(0 AS BIGINT)) AS n_preterm,
        COALESCE(c.n_known_ga, CAST(0 AS BIGINT)) AS n_known_ga,
        COALESCE(c.n_missing_ga, CAST(0 AS BIGINT)) AS n_missing_ga,
        COALESCE(c.n_lbw, CAST(0 AS BIGINT)) AS n_lbw,
        COALESCE(c.n_known_bw, CAST(0 AS BIGINT)) AS n_known_bw,
        COALESCE(c.n_missing_bw, CAST(0 AS BIGINT)) AS n_missing_bw
    FROM categories AS d LEFT JOIN counts AS c
        ON d.education_code IS NOT DISTINCT FROM c.education_code
            AND d.education_status = c.education_status
            AND d.is_education_eligible = c.is_education_eligible
)
SELECT *, n_births = 0 AS is_structural_zero,
    CAST(n_preterm AS DOUBLE) * 100 / NULLIF(n_known_ga, 0) AS ptb_pct,
    CAST(n_lbw AS DOUBLE) * 100 / NULLIF(n_known_bw, 0) AS lbw_pct
FROM filled ORDER BY education_status, education_code, is_education_eligible
