{{ config(
    enabled=var('tpehg_signal_enabled', false),
    materialized='gold_tpehg_signal_candidate',
    schema=var('tpehg_signal_schema', 'gold_test_tpehg_signal_unconfigured'),
    tags=['tpehg_signal']
) }}

WITH source_channels AS (
    SELECT DISTINCT
        signal_name,
        is_filtered,
        sampling_frequency_hz
    FROM {{ tpehg_signal_input('signal_sample') }}
)
SELECT
    {{ tpehg_signal_channel_key('signal_name') }} AS channel_key,
    signal_name,
    TRY_CAST(REGEXP_EXTRACT(signal_name, '^([123])', 1) AS INTEGER) AS channel_number,
    CASE TRY_CAST(REGEXP_EXTRACT(signal_name, '^([123])', 1) AS INTEGER)
        WHEN 1 THEN 'S1'
        WHEN 2 THEN 'S2'
        WHEN 3 THEN 'S3'
    END AS channel_label,
    CASE TRY_CAST(REGEXP_EXTRACT(signal_name, '^([123])', 1) AS INTEGER)
        WHEN 1 THEN 'E2-E1'
        WHEN 2 THEN 'E2-E3'
        WHEN 3 THEN 'E4-E3'
    END AS electrode_pair,
    is_filtered,
    CASE
        WHEN is_filtered THEN REGEXP_EXTRACT(signal_name, '^[123]_(DOCFILT-.+)$', 1)
        ELSE 'unfiltered'
    END AS filter_specification,
    sampling_frequency_hz,
    'ADC_count' AS raw_unit,
    'mV' AS physical_unit,
    '0.3.0' AS silver_contract_version,
    'lakehouse.silver_030.signal_sample' AS source_relation,
    CAST(2064890195327157217 AS BIGINT) AS source_snapshot_id,
    FALSE AS is_safe_for_public_serving
FROM source_channels
