{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

WITH sample_profile AS (
    SELECT
        record_id,
        COUNT(*) AS sample_frame_count,
        COUNT(DISTINCT signal_name) AS observed_channel_count,
        COUNT(DISTINCT second_index) AS observed_second_count,
        SUM(n_samples) AS observed_sample_points,
        COUNT_IF(in_filter_transient) AS filter_transient_frame_count,
        COUNT(DISTINCT replay_session) AS retained_replay_session_count
    FROM {{ ref('fact_signal_sample') }}
    GROUP BY record_id
),
logical_seconds AS (
    SELECT
        record_id,
        second_index,
        MAX(n_deliveries) AS delivery_count
    FROM {{ ref('fact_signal_sample') }}
    GROUP BY record_id, second_index
),
replay_profile AS (
    SELECT
        record_id,
        SUM(delivery_count) AS total_replay_deliveries,
        SUM(delivery_count - 1) AS duplicate_replay_delivery_count,
        COUNT_IF(delivery_count > 1) AS duplicated_logical_second_count,
        MAX(delivery_count) AS max_deliveries_per_second
    FROM logical_seconds
    GROUP BY record_id
)
SELECT
    r.record_id,
    r.source_system,
    r.country_iso3,
    r.gestational_age_at_birth_weeks,
    r.is_preterm,
    r.ga_method,
    r.gestational_age_at_recording_weeks,
    r.recording_group,
    r.n_signals AS expected_channel_count,
    r.sampling_frequency_hz AS header_sampling_frequency_hz,
    r.n_samples AS expected_samples_per_channel,
    CAST(CEILING(r.duration_seconds) AS BIGINT) AS expected_second_count,
    r.duration_seconds,
    r.streamed_seconds AS silver_streamed_second_count,
    r.is_stream_complete AS silver_complete_flag,
    COALESCE(s.sample_frame_count, 0) AS sample_frame_count,
    COALESCE(s.observed_channel_count, 0) AS observed_channel_count,
    COALESCE(s.observed_second_count, 0) AS observed_second_count,
    r.n_samples * r.n_signals AS expected_sample_points,
    COALESCE(s.observed_sample_points, 0) AS observed_sample_points,
    100.0 * COALESCE(s.observed_sample_points, 0)
        / NULLIF(r.n_samples * r.n_signals, 0) AS sample_coverage_percent,
    COALESCE(s.filter_transient_frame_count, 0) AS filter_transient_frame_count,
    COALESCE(s.retained_replay_session_count, 0) AS retained_replay_session_count,
    COALESCE(p.total_replay_deliveries, 0) AS total_replay_deliveries,
    COALESCE(p.duplicate_replay_delivery_count, 0) AS n_duplicate_replay_deliveries,
    COALESCE(p.duplicated_logical_second_count, 0) AS duplicated_logical_second_count,
    COALESCE(p.max_deliveries_per_second, 0) AS max_deliveries_per_second,
    (
        CASE WHEN r.mother_age_years_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.parity_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.prior_abortions_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.mother_weight_kg_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.hypertension_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.diabetes_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.bleeding_first_trimester_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.bleeding_second_trimester_status = 'unknown' THEN 1 ELSE 0 END
        + CASE WHEN r.smoker_status = 'unknown' THEN 1 ELSE 0 END
    ) AS clinical_unknown_field_count,
    CASE
        WHEN COALESCE(s.sample_frame_count, 0) = 0 THEN 'not_streamed'
        WHEN r.is_stream_complete
            AND COALESCE(s.observed_channel_count, 0) = r.n_signals
            AND COALESCE(s.observed_sample_points, 0) = r.n_samples * r.n_signals
            THEN 'complete'
        ELSE 'partial'
    END AS stream_coverage_status,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.signal_record' AS record_source_relation,
    CAST(2330340160857076772 AS BIGINT) AS record_source_snapshot_id,
    'lakehouse.silver_030.signal_sample' AS sample_source_relation,
    CAST(2064890195327157217 AS BIGINT) AS sample_source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM {{ ref('fact_signal_record') }} AS r
LEFT JOIN sample_profile AS s ON r.record_id = s.record_id
LEFT JOIN replay_profile AS p ON r.record_id = p.record_id
