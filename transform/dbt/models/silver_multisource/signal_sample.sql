{#- silver.signal_sample: EHG samples streamed from Kafka (bronze.stream__tpehg_signal),
    de-duplicated across replay sessions. One row = record x second x signal (20 samples at
    20 Hz). Every replayer restart sends the record again with a new session, so the first
    message received for (record, second) wins (kafka_timestamp, then partition/offset).
    docs/silver/multisource.md, contract 0.3.0 section 5.8. -#}
{{ config(materialized='table') }}

WITH msg AS (
    SELECT
        trim(s.kafka_key) AS record_id,
        json_extract_scalar(s.kafka_value, '$.session') AS replay_session,
        CAST(json_extract_scalar(s.kafka_value, '$.second') AS INTEGER) AS second_index,
        CAST(json_extract_scalar(s.kafka_value, '$.start_sample') AS INTEGER) AS start_sample,
        CAST(json_extract_scalar(s.kafka_value, '$.fs') AS DOUBLE) AS sampling_frequency_hz,
        CAST(json_extract(s.kafka_value, '$.signals') AS MAP (VARCHAR, ARRAY(INTEGER))) AS signals,
        s.kafka_timestamp,
        s.kafka_partition,
        s.kafka_offset,
        s._batch_id,
        row_number() OVER (
            PARTITION BY
                trim(s.kafka_key), CAST(json_extract_scalar(s.kafka_value, '$.second') AS INTEGER)
            ORDER BY s.kafka_timestamp, s.kafka_partition, s.kafka_offset
        ) AS delivery_rank,
        count(*) OVER (
            PARTITION BY
                trim(s.kafka_key), CAST(json_extract_scalar(s.kafka_value, '$.second') AS INTEGER)
        ) AS n_deliveries
    FROM {{ source('bronze', 'stream__tpehg_signal') }} AS s
),

gains AS (
    -- ADC gain per signal from the WFDB header (13107/mV for TPEHG)
    SELECT
        trim(record_name) AS record_id,
        trim(description) AS signal_name,
        try_cast(split_part(trim(adc_gain), '/', 1) AS DOUBLE) AS adc_gain,
        coalesce(try_cast(trim(adc_zero) AS INTEGER), 0) AS adc_zero
    FROM {{ source('bronze', 'physionet__tpehg_signals') }}
    WHERE _source_version = {{ latest_source_version('physionet__tpehg_signals') }}
),

durations AS (
    SELECT
        trim(record_name) AS record_id,
        try_cast(trim(n_samples) AS DOUBLE) / try_cast(trim(sampling_frequency) AS DOUBLE)
            AS duration_seconds
    FROM {{ source('bronze', 'physionet__tpehg_records') }}
    WHERE _source_version = {{ latest_source_version('physionet__tpehg_records') }}
)

SELECT
    m.record_id,
    m.second_index,
    sig.signal_name,
    m.start_sample,
    m.sampling_frequency_hz,
    sig.adc_values,
    transform(sig.adc_values, v -> (v - g.adc_zero) / g.adc_gain) AS values_mv,
    cardinality(sig.adc_values) AS n_samples,
    strpos(sig.signal_name, 'DOCFILT') > 0 AS is_filtered,
    -- filtered channels: drop the first and last 180 s (filter transients, PhysioNet note)
    strpos(sig.signal_name, 'DOCFILT') > 0
    AND (m.second_index < 180 OR m.second_index >= d.duration_seconds - 180) AS in_filter_transient,
    m.replay_session,
    m.n_deliveries,
    m.kafka_timestamp,
    m._batch_id,
    'physionet_tpehg_stream' AS source_system,
    '{{ var("silver_contract_version") }}' AS silver_contract_version,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
FROM msg AS m
CROSS JOIN UNNEST(map_keys(m.signals), map_values(m.signals)) AS sig (signal_name, adc_values)
LEFT JOIN gains AS g ON m.record_id = g.record_id AND sig.signal_name = g.signal_name
LEFT JOIN durations AS d ON m.record_id = d.record_id
WHERE m.delivery_rank = 1
