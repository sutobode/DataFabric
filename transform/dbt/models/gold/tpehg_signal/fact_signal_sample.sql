{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

SELECT
    *,
    {{ tpehg_signal_channel_key('signal_name') }} AS channel_key,
    TO_HEX(SHA256(TO_UTF8(CONCAT_WS(
        '|', record_id, CAST(second_index AS VARCHAR), signal_name
    )))) AS sample_frame_key,
    'lakehouse.silver_030.signal_sample' AS source_relation,
    CAST(2064890195327157217 AS BIGINT) AS source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM {{ tpehg_signal_input('signal_sample') }}
