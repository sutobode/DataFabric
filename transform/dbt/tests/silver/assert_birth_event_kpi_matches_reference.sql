{#- Gate G10 (docs/silver/contract.md 6.3, 8): PTB / LBW of the US file (all records,
    denominator = known values) must match seeds/ref__kpi_reference.csv within tolerance.
    Disabled with --vars '{kpi_reference_check: false}' for fixture runs. -#}
{{ config(enabled=var('kpi_reference_check', true)) }}

WITH observed AS (
    SELECT
        data_year,
        'ptb_rate' AS metric,
        100.0 * count_if(is_preterm) / nullif(count(is_preterm), 0) AS observed_pct
    FROM {{ ref('birth_event') }}
    WHERE data_year IN ({{ var('data_years') | join(', ') }}) AND in_us_total
    GROUP BY data_year
    UNION ALL
    SELECT
        data_year,
        'lbw_rate' AS metric,
        100.0 * count_if(is_lbw) / nullif(count(is_lbw), 0) AS observed_pct
    FROM {{ ref('birth_event') }}
    WHERE data_year IN ({{ var('data_years') | join(', ') }}) AND in_us_total
    GROUP BY data_year
)

SELECT
    o.data_year,
    o.metric,
    o.observed_pct,
    r.expected_pct,
    r.tolerance_pp
FROM observed AS o
INNER JOIN {{ ref('ref__kpi_reference') }} AS r
    ON o.data_year = r.data_year AND o.metric = r.metric
WHERE o.observed_pct IS NULL OR abs(o.observed_pct - r.expected_pct) > r.tolerance_pp
