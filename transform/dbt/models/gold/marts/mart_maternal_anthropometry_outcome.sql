{{ config(enabled=var('gold_marts_enabled', false), materialized='gold_mart_candidate', schema=var('mart_schema', 'gold_test_unconfigured')) }}

WITH aggregated AS (
    SELECT data_year, cohort_id, factor_name, source_variable, factor_semantics, stratum_key,
        category_code, factor_status, is_factor_eligible,
        {% for name in anthropometry_counts() %}
        SUM({{ name }}) AS {{ name }}{{ ',' if not loop.last }}
        {% endfor %}
    FROM {{ ref('int_maternal_anthropometry_partial') }}
    WHERE data_year = CAST('__MART_YEAR__' AS INTEGER)
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
), labeled AS (
    SELECT a.*, CAST(a.category_code AS INTEGER) AS category_order,
        r.label_en AS category_label_en, r.label_vi AS category_label_vi,
        r.valid_from_year AS source_valid_from_year,
        r.valid_to_year AS source_valid_to_year,
        r.verified_against AS source_verified_against
    FROM aggregated AS a
    LEFT JOIN {{ anthropometry_ref_input() }} AS r
        ON a.is_factor_eligible AND r.variable = a.source_variable
        AND r.code = a.category_code AND r.missing_state = 'valid'
        AND a.data_year BETWEEN r.valid_from_year AND r.valid_to_year
)
SELECT
    {{ mart_metadata() }},
    CAST({{ var('extended_maternal_snapshot', 0) }} AS BIGINT) AS silver_maternal_snapshot_id,
    CAST({{ var('anthropometry_ref_snapshot', 0) }} AS BIGINT) AS silver_reference_snapshot_id,
    CAST('anthropometry_descriptive_0.1.0' AS VARCHAR) AS factor_contract_version,
    CAST('descriptive_association' AS VARCHAR) AS analysis_kind,
    labeled.*,
    SUM(n_births) OVER factor_scope AS n_factor_scope_births,
    SUM(n_factor_eligible) OVER factor_scope AS n_factor_scope_eligible,
    SUM(n_factor_ineligible) OVER factor_scope AS n_factor_scope_ineligible,
    CAST(SUM(n_factor_eligible) OVER factor_scope AS DOUBLE) * 100
        / NULLIF(SUM(n_births) OVER factor_scope, 0) AS factor_eligible_pct,
    CAST(SUM(n_factor_ineligible) OVER factor_scope AS DOUBLE) * 100
        / NULLIF(SUM(n_births) OVER factor_scope, 0) AS factor_missing_pct,
    CAST(n_births AS DOUBLE) * 100 / NULLIF(SUM(n_births) OVER factor_scope, 0)
        AS stratum_pct_of_cohort,
    {{ mart_rates_policy() }}
FROM labeled
WINDOW factor_scope AS (PARTITION BY data_year, cohort_id, factor_name)
