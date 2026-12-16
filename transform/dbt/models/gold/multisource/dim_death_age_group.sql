{{ config(enabled=var('infant_mortality_enabled', false), materialized='gold_infant_mortality_candidate', schema=var('infant_mortality_schema', 'gold_test_unconfigured'), tags=['infant_mortality']) }}

SELECT
    {{ infant_death_age_key('age_group') }} AS death_age_group_key,
    age_group AS death_age_group,
    age_group_order,
    min_age_days,
    max_age_days,
    is_neonatal_death,
    CAST('NCHS_LINKED_AGEDX' AS VARCHAR) AS classification_source,
    CAST('lakehouse.silver_030.infant_outcome' AS VARCHAR) AS source_relation,
    CAST(4894865713247272759 AS BIGINT) AS source_snapshot_id,
    FALSE AS is_overlapping_category
FROM (VALUES
    ('early_neonatal', 1, 0, 6, TRUE),
    ('late_neonatal', 2, 7, 27, TRUE),
    ('postneonatal', 3, 28, 364, FALSE),
    ('unknown', 4, NULL, NULL, NULL)
) AS g(age_group, age_group_order, min_age_days, max_age_days, is_neonatal_death)
