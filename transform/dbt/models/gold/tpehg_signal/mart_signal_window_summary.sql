{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

WITH expanded AS (
    SELECT
        s.record_id,
        s.channel_key,
        s.signal_name,
        s.is_filtered,
        s.sampling_frequency_hz,
        s.second_index,
        CAST(FLOOR(s.second_index / 60.0) AS BIGINT) AS window_index,
        value_mv
    FROM {{ ref('fact_signal_sample') }} AS s
    INNER JOIN {{ ref('fact_signal_record') }} AS r
        ON s.record_id = r.record_id
    CROSS JOIN UNNEST(s.values_mv) AS sample_value (value_mv)
    WHERE r.is_stream_complete
        AND NOT s.in_filter_transient
),
summarized AS (
    SELECT
        record_id,
        channel_key,
        signal_name,
        is_filtered,
        sampling_frequency_hz,
        window_index,
        COUNT(DISTINCT second_index) AS observed_second_count,
        COUNT(value_mv) AS signal_sample_count,
        MIN(value_mv) AS sample_min_mv,
        MAX(value_mv) AS sample_max_mv,
        AVG(value_mv) AS sample_mean_mv,
        STDDEV_POP(value_mv) AS sample_stddev_pop_mv
    FROM expanded
    GROUP BY 1, 2, 3, 4, 5, 6
    HAVING COUNT(DISTINCT second_index) = 60 AND COUNT(value_mv) = 1200
)
SELECT
    TO_HEX(SHA256(TO_UTF8(CONCAT_WS(
        '|', s.record_id, s.signal_name, CAST(s.window_index * 60 AS VARCHAR)
    )))) AS window_key,
    s.record_id AS record_id,
    r.is_preterm,
    r.recording_group,
    s.channel_key,
    s.signal_name,
    s.is_filtered,
    s.sampling_frequency_hz,
    window_index * 60 AS window_start_second,
    window_index * 60 + 60 AS window_end_second,
    60 AS window_duration_seconds,
    observed_second_count,
    signal_sample_count,
    sample_min_mv,
    sample_max_mv,
    sample_mean_mv,
    sample_stddev_pop_mv,
    'mV' AS physical_unit,
    'exclude Silver in_filter_transient; retain only 60 complete seconds' AS filter_policy,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.signal_record' AS record_source_relation,
    CAST(2330340160857076772 AS BIGINT) AS record_source_snapshot_id,
    'lakehouse.silver_030.signal_sample' AS sample_source_relation,
    CAST(2064890195327157217 AS BIGINT) AS sample_source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM summarized AS s
INNER JOIN {{ ref('fact_signal_record') }} AS r
    ON s.record_id = r.record_id
