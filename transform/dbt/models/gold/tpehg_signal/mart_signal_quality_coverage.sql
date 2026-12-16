{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

WITH expected AS (
    SELECT
        r.record_id,
        r.is_preterm,
        r.n_samples AS expected_sample_points,
        CAST(CEILING(r.duration_seconds) AS BIGINT) AS expected_second_count,
        r.is_stream_complete AS silver_complete_flag,
        c.channel_key,
        c.signal_name,
        c.channel_label,
        c.is_filtered,
        c.sampling_frequency_hz AS expected_sampling_frequency_hz
    FROM {{ ref('fact_signal_record') }} AS r
    CROSS JOIN {{ ref('dim_signal_channel') }} AS c
),
observed AS (
    SELECT
        record_id,
        signal_name,
        COUNT(*) AS observed_frame_count,
        COUNT(DISTINCT second_index) AS observed_second_count,
        MIN(second_index) AS first_second_index,
        MAX(second_index) AS last_second_index,
        SUM(n_samples) AS observed_sample_points,
        COUNT_IF(in_filter_transient) AS filter_transient_frame_count,
        MIN(sampling_frequency_hz) AS min_observed_sampling_frequency_hz,
        MAX(sampling_frequency_hz) AS max_observed_sampling_frequency_hz,
        SUM(CARDINALITY(FILTER(values_mv, value -> value IS NULL))) AS null_physical_value_count,
        COUNT_IF(CARDINALITY(adc_values) <> n_samples OR CARDINALITY(values_mv) <> n_samples)
            AS array_length_mismatch_count
    FROM {{ ref('fact_signal_sample') }}
    GROUP BY record_id, signal_name
)
SELECT
    TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|', e.record_id, e.signal_name)))) AS coverage_key,
    e.record_id,
    e.is_preterm,
    e.channel_key,
    e.signal_name,
    e.channel_label,
    e.is_filtered,
    e.expected_sampling_frequency_hz,
    e.expected_sample_points,
    e.expected_second_count,
    COALESCE(o.observed_frame_count, 0) AS observed_frame_count,
    COALESCE(o.observed_second_count, 0) AS observed_second_count,
    o.first_second_index,
    o.last_second_index,
    GREATEST(e.expected_second_count - COALESCE(o.observed_second_count, 0), 0)
        AS missing_second_count,
    COALESCE(o.observed_sample_points, 0) AS observed_sample_points,
    GREATEST(e.expected_sample_points - COALESCE(o.observed_sample_points, 0), 0)
        AS missing_sample_point_count,
    100.0 * COALESCE(o.observed_sample_points, 0)
        / NULLIF(e.expected_sample_points, 0) AS sample_coverage_percent,
    COALESCE(o.filter_transient_frame_count, 0) AS filter_transient_frame_count,
    COALESCE(o.null_physical_value_count, 0) AS null_physical_value_count,
    COALESCE(o.array_length_mismatch_count, 0) AS array_length_mismatch_count,
    o.min_observed_sampling_frequency_hz,
    o.max_observed_sampling_frequency_hz,
    e.silver_complete_flag,
    CASE
        WHEN COALESCE(o.observed_frame_count, 0) = 0 THEN 'not_streamed'
        WHEN COALESCE(o.observed_second_count, 0) = e.expected_second_count
            AND o.first_second_index = 0
            AND o.last_second_index = e.expected_second_count - 1
            AND o.observed_sample_points = e.expected_sample_points
            AND COALESCE(o.null_physical_value_count, 0) = 0
            AND COALESCE(o.array_length_mismatch_count, 0) = 0
            AND o.min_observed_sampling_frequency_hz = e.expected_sampling_frequency_hz
            AND o.max_observed_sampling_frequency_hz = e.expected_sampling_frequency_hz
            THEN 'complete'
        ELSE 'partial_or_irregular'
    END AS quality_status,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.signal_record' AS record_source_relation,
    CAST(2330340160857076772 AS BIGINT) AS record_source_snapshot_id,
    'lakehouse.silver_030.signal_sample' AS sample_source_relation,
    CAST(2064890195327157217 AS BIGINT) AS sample_source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM expected AS e
LEFT JOIN observed AS o
    ON e.record_id = o.record_id AND e.signal_name = o.signal_name
