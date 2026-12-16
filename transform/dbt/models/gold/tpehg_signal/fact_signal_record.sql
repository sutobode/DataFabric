{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

SELECT
    *,
    'lakehouse.silver_030.signal_record' AS source_relation,
    CAST(2330340160857076772 AS BIGINT) AS source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM {{ tpehg_signal_input('signal_record') }}
